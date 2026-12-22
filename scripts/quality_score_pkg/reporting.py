"""Chapter aggregation, trend analysis, and Markdown formatters."""

import time
from pathlib import Path
from typing import Any, Dict, Optional

from .constants import DEFAULT_THRESHOLD, DIMENSIONS, EMOTION_LIMITATIONS, SCORE_DIR, SCORE_LIMITATIONS, SCORE_SCOPE, VERSION
from .scorers_content import score_dialogue, score_emotional_impact, score_readability, score_structure
from .scorers_style import score_ai_control, score_rhythm, score_style_consistency
from .utils import count_chars, get_grade, load_json, observation_boundary, statistical_issue

def score_chapter(
    text: str,
    chapter: int,
    book_dir: Optional[Path] = None,
    file_path: Optional[str] = None,
) -> Dict[str, Any]:
    """汇总七维启发式观察；不执行独立机器门禁或语义审稿。"""

    dimensions_results = {
        "ai_control": score_ai_control(text),
        "rhythm": score_rhythm(text, book_dir, chapter),
        "style_consistency": score_style_consistency(text, book_dir),
        "emotional_impact": score_emotional_impact(text),
        "structure": score_structure(text),
        "dialogue": score_dialogue(text),
        "readability": score_readability(text),
    }
    for dim_result in dimensions_results.values():
        dim_result["score_scope"] = SCORE_SCOPE

    # 加权总分
    total = 0.0
    for dim in DIMENSIONS:
        key = dim["key"]
        weight = dim["weight"]
        score = dimensions_results[key]["score"]
        total += score * weight / 100

    total = round(total, 1)
    grade, grade_label = get_grade(total)

    # 汇总所有问题
    all_issues = []
    for dim in DIMENSIONS:
        key = dim["key"]
        for issue in dimensions_results[key].get("issues", []):
            all_issues.append(f"[{dim['name']}] {issue}")

    # 维度雷达数据
    radar = []
    for dim in DIMENSIONS:
        key = dim["key"]
        radar.append({
            "dimension": dim["name"],
            "key": key,
            "score": dimensions_results[key]["score"],
            "weight": dim["weight"],
        })

    non_ws, cjk = count_chars(text)

    result = {
        "schema_version": "1.0.0",
        "version": VERSION,
        "chapter": chapter,
        "file": file_path or "",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_score": total,
        "grade": grade,
        "grade_label": grade_label,
        "char_count": {"total": non_ws, "chinese": cjk},
        "dimensions": {k: v for k, v in dimensions_results.items()},
        "radar": radar,
        "issues": all_issues,
        "issue_count": len(all_issues),
        "passed": total >= DEFAULT_THRESHOLD,
        "passed_scope": "heuristic_threshold_only",
        "heuristic_threshold": {"value": DEFAULT_THRESHOLD, "met": total >= DEFAULT_THRESHOLD},
        **observation_boundary(),
    }

    return result


def format_markdown_report(result: Dict[str, Any]) -> str:
    """展示统计观察；旧 grade_label/passed 不作为文学结论。"""
    dim_names = {dim["key"]: dim["name"] for dim in DIMENSIONS}
    grade, grade_label = get_grade(result["total_score"])
    threshold_met = result["total_score"] >= DEFAULT_THRESHOLD
    lines = []
    lines.append(f"# 第{result['chapter']}章 质量评分报告（启发式统计观察）")
    lines.append("")
    lines.append(SCORE_LIMITATIONS)
    lines.append(EMOTION_LIMITATIONS)
    lines.append("")
    lines.append(f"**统计总分**: {result['total_score']} / 100  "
                 f"**统计分段**: {grade} ({grade_label})  "
                 f"**统计阈值**: {'达到' if threshold_met else '低于'} {DEFAULT_THRESHOLD}")
    lines.append("**语义复核**: 未运行（not_run）；无文学判断结果。")
    lines.append("**机器门禁**: 未运行（not_run）；本工具没有执行独立门禁。")
    lines.append("兼容字段 passed 与 score 退出码 0/1 仅表示达到/低于统计阈值。")
    lines.append(f"**字数**: {result['char_count']['total']} 字 "
                 f"(汉字 {result['char_count']['chinese']})")
    lines.append(f"**时间**: {result['timestamp']}")
    lines.append("")

    # 维度评分表
    lines.append("## 维度评分")
    lines.append("")
    lines.append("| 统计维度 | 权重 | 得分 | 规则提示（待结合原文复核） |")
    lines.append("|------|------|------|----------|")
    for item in result["radar"]:
        dim_key = item["key"]
        dim_result = result["dimensions"][dim_key]
        issues = [statistical_issue(issue) for issue in dim_result.get("issues", [])]
        issue_summary = "; ".join(issues[:2]) if issues else "—"
        if len(issues) > 2:
            issue_summary += f" 等{len(issues)}项"
        name = dim_names.get(dim_key, item['dimension'])
        lines.append(f"| {name} | {item['weight']}% | "
                     f"{item['score']} | {issue_summary} |")
    lines.append("")

    # 雷达图（文本）
    lines.append("## 维度雷达图")
    lines.append("")
    lines.append("```")
    for item in result["radar"]:
        bar_len = int(item["score"] / 5)
        bar = "█" * bar_len + "░" * (20 - bar_len)
        name = dim_names.get(item["key"], item["dimension"])
        lines.append(f"{name:<8} {bar} {item['score']}")
    lines.append("```")
    lines.append("")

    # 问题清单
    if result["issues"]:
        lines.append("## 统计规则提示（兼容字段 issues）")
        lines.append("")
        for i, issue in enumerate(result["issues"], 1):
            lines.append(f"{i}. {statistical_issue(issue)}")
        lines.append("")

    # 详细数据
    lines.append("## 详细数据")
    lines.append("")
    for item in result["radar"]:
        dim_key = item["key"]
        dim_result = result["dimensions"][dim_key]
        name = dim_names.get(dim_key, item["dimension"])
        lines.append(f"### {name} ({item['score']}分)")
        lines.append("")
        details = dim_result.get("details", {})
        for k, v in details.items():
            if isinstance(v, list):
                if v:
                    lines.append(f"- **{k}**: {len(v)} 项")
                continue
            lines.append(f"- **{k}**: {v}")
        lines.append("")

    return "\n".join(lines)


# =========================================================
# 趋势分析
# =========================================================

def analyze_trend(book_dir: Path, from_ch: int, to_ch: int) -> Dict[str, Any]:
    """汇总多章统计趋势；旧报告缺少审核状态时不从高分推断通过。"""
    score_dir = book_dir / SCORE_DIR
    if not score_dir.exists():
        return {"ok": False, "error": f"评分目录不存在: {score_dir}"}

    chapters = []
    for ch in range(from_ch, to_ch + 1):
        score_file = score_dir / f"quality_ch{ch}.json"
        if score_file.exists():
            data = load_json(score_file)
            if data:
                chapters.append({
                    "chapter": ch,
                    "total": data.get("total_score", 0),
                    "grade": data.get("grade", "?"),
                    "dimensions": {k: v.get("score", 0) for k, v in data.get("dimensions", {}).items()},
                    "issue_count": data.get("issue_count", 0),
                    "heuristic_threshold": {"value": DEFAULT_THRESHOLD,
                                            "met": data.get("total_score", 0) >= DEFAULT_THRESHOLD},
                    **observation_boundary(),
                })

    if not chapters:
        return {"ok": False, "error": f"未找到 {from_ch}-{to_ch} 章的评分文件"}

    # 统计
    totals = [c["total"] for c in chapters]
    avg_total = sum(totals) / len(totals)
    min_total = min(totals)
    max_total = max(totals)

    if len(totals) > 1:
        variance = sum((t - avg_total) ** 2 for t in totals) / len(totals)
        std_dev = variance ** 0.5
    else:
        std_dev = 0

    # 各维度趋势
    dim_keys = [d["key"] for d in DIMENSIONS]
    dim_trends = {}
    for key in dim_keys:
        values = [c["dimensions"].get(key, 0) for c in chapters]
        dim_trends[key] = {
            "avg": round(sum(values) / len(values), 1) if values else 0,
            "min": min(values) if values else 0,
            "max": max(values) if values else 0,
        }

    # 趋势方向
    if len(totals) >= 3:
        first_half = sum(totals[:len(totals) // 2]) / (len(totals) // 2)
        second_half = sum(totals[len(totals) // 2:]) / (len(totals) - len(totals) // 2)
        if second_half - first_half > 3:
            trend = "上升"
        elif first_half - second_half > 3:
            trend = "下降"
        else:
            trend = "稳定"
    else:
        trend = "数据不足"

    return {
        "ok": True,
        "from_chapter": from_ch,
        "to_chapter": to_ch,
        "chapter_count": len(chapters),
        "avg_score": round(avg_total, 1),
        "min_score": min_total,
        "max_score": max_total,
        "std_dev": round(std_dev, 1),
        "trend": trend,
        "dim_trends": dim_trends,
        "chapters": chapters,
        **observation_boundary(),
    }


def format_trend_markdown(trend: Dict[str, Any]) -> str:
    """格式化趋势报告为 Markdown。"""
    if not trend.get("ok"):
        return f"趋势分析失败: {trend.get('error', '未知错误')}"

    lines = []
    lines.append(f"# 质量趋势报告（启发式统计观察） ({trend['from_chapter']}-{trend['to_chapter']}章)")
    lines.append("")
    lines.append(SCORE_LIMITATIONS)
    lines.append(EMOTION_LIMITATIONS)
    lines.append("**语义复核**: 未运行（not_run）；统计分数变化不代表文学质量变化。")
    lines.append("**机器门禁**: 未运行（not_run）；历史报告中的高分或 passed 不作为门禁证据。")
    lines.append("")
    lines.append(f"**章节数**: {trend['chapter_count']}  "
                 f"**均分**: {trend['avg_score']}  "
                 f"**最低**: {trend['min_score']}  "
                 f"**最高**: {trend['max_score']}  "
                 f"**标准差**: {trend['std_dev']}  "
                 f"**趋势**: {trend['trend']}")
    lines.append("")

    # 趋势图
    lines.append("## 统计总分趋势（字母仅表示统计分段）")
    lines.append("```")
    for c in trend["chapters"]:
        bar_len = int(c["total"] / 5)
        bar = "█" * bar_len + "░" * (20 - bar_len)
        lines.append(f"第{c['chapter']:>3}章 {bar} {c['total']} ({c['grade']})")
    lines.append("```")
    lines.append("")

    # 维度趋势
    lines.append("## 维度趋势")
    lines.append("")
    lines.append("| 维度 | 均分 | 最低 | 最高 |")
    lines.append("|------|------|------|------|")
    dim_names = {d["key"]: d["name"] for d in DIMENSIONS}
    for key, vals in trend["dim_trends"].items():
        name = dim_names.get(key, key)
        lines.append(f"| {name} | {vals['avg']} | {vals['min']} | {vals['max']} |")
    lines.append("")

    return "\n".join(lines)
