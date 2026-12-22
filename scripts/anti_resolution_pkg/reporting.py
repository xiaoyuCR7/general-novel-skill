"""Chapter/book reporting and volume pacing quota check."""

import json
import os
import re

from .constants import CHAPTER_NUM_RE, TYPE_LABELS
from .cooling import (
    check_conflict_cooldown, check_foreshadow_cooldown,
    check_new_character_reveal, parse_chapter_summaries, parse_foreshadow_ledger,
)
from .detectors import detect_all_resolutions
from .hooks import check_hook_sufficiency, check_question_delta, detect_hooks, hook_strength_level
from .utils import _read_file, extract_chapter_number

def run_chapter_check(text, check_hooks=True, check_delta=True, is_final_volume=False):
    """对单章文本运行全部速决检查。

    返回 {
      "resolution_issues": [...],
      "hook_issues": [...],
      "delta_issues": [...],
      "hook_strength": "强/中/弱/无",
      "question_delta": int,
      "start_questions": int,
      "end_questions": int,
      "total_blocking": int,
      "total_warn": int,
      "passed": bool,
    }
    """
    resolution_issues = detect_all_resolutions(text)

    hook_issues = []
    hook_strength = "无"
    hooks = {"strong": [], "medium": [], "weak": []}
    if check_hooks:
        has_hook, hook_strength, hook_issues, hooks = check_hook_sufficiency(text)

    delta_issues = []
    delta = 0
    start_q = 0
    end_q = 0
    if check_delta:
        delta, start_q, end_q, delta_issues = check_question_delta(text, is_final_volume)

    all_issues = resolution_issues + hook_issues + delta_issues
    blocking_count = sum(1 for i in all_issues if i.get("severity") == "blocking")
    warn_count = sum(1 for i in all_issues if i.get("severity") == "warn")

    return {
        "resolution_issues": resolution_issues,
        "hook_issues": hook_issues,
        "delta_issues": delta_issues,
        "hooks": hooks,
        "hook_strength": hook_strength,
        "question_delta": delta,
        "start_questions": start_q,
        "end_questions": end_q,
        "total_blocking": blocking_count,
        "total_warn": warn_count,
        "passed": blocking_count == 0,
    }



def print_check_report(result, chapter_num=None, show_fix_hints=False):
    """打印速决检查报告。"""
    sep = "=" * 16
    title = "反速决守卫检测报告"
    if chapter_num:
        title += f"（第{chapter_num}章）"
    print(f"\n{sep} {title} {sep}")

    # 速决模式
    print("\n【速决模式检测】")
    res_issues = result["resolution_issues"]
    if res_issues:
        print(f"  命中 {len(res_issues)} 处：")
        for issue in res_issues:
            tlabel = TYPE_LABELS.get(issue["type"], issue["type"])
            sev = issue["severity"]
            loc = issue["location"]
            print(f"    [{sev}] {tlabel}（{loc}）：{issue['description']}")
            if "context" in issue:
                print(f"      上下文：{issue['context']}")
            if show_fix_hints:
                print(f"      → 建议：{issue['suggestion']}")
    else:
        print("  命中 0 处")

    # 钩子
    print("\n【钩子充足度】")
    print(f"  最强钩子等级：{result['hook_strength']}")
    hooks = result.get("hooks", {})
    all_hooks = hooks.get("strong", []) + hooks.get("medium", []) + hooks.get("weak", [])
    if all_hooks:
        print(f"  检测到钩子 {len(all_hooks)} 个：")
        for h in all_hooks[:5]:
            print(f"    [{h['strength']}] {h['pattern']}：{h['match']}")
    if result["hook_issues"]:
        for issue in result["hook_issues"]:
            print(f"  [{issue['severity']}] {issue['description']}")
            if show_fix_hints:
                print(f"    → 建议：{issue['suggestion']}")

    # 问题增量
    print("\n【问题增量检查】")
    print(f"  章初问题估算：{result['start_questions']}")
    print(f"  章末问题估算：{result['end_questions']}")
    delta = result["question_delta"]
    delta_str = f"+{delta}" if delta > 0 else str(delta)
    print(f"  问题增量：{delta_str}")
    if result["delta_issues"]:
        for issue in result["delta_issues"]:
            print(f"  [{issue['severity']}] {issue['description']}")
            if show_fix_hints:
                print(f"    → 建议：{issue['suggestion']}")

    # 总结
    print(f"\n{sep} 检测总结 {sep}")
    print(f"  blocking：{result['total_blocking']} 处 / warn：{result['total_warn']} 处")
    status = "PASS" if result["passed"] else "FAIL"
    print(f"  结论：{status}")
    if not result["passed"]:
        print("  （blocking > 0 判定为 FAIL）")


def print_cooling_report(foreshadow_violations, conflict_violations, char_violations):
    """打印冷却期检查报告。"""
    sep = "=" * 16
    print(f"\n{sep} 冷却期违规检查 {sep}")

    print("\n【伏笔冷却违规】")
    if foreshadow_violations:
        print(f"  违规 {len(foreshadow_violations)} 项：")
        for v in foreshadow_violations:
            print(f"    [{v['severity']}] {v['description']}")
            print(f"      → 建议：{v['suggestion']}")
    else:
        print("  未检测到违规")

    print("\n【冲突类型冷却违规】")
    if conflict_violations:
        print(f"  违规 {len(conflict_violations)} 项：")
        for v in conflict_violations:
            print(f"    [{v['severity']}] {v['description']}")
            print(f"      → 建议：{v['suggestion']}")
    else:
        print("  未检测到违规")

    print("\n【新角色背景速揭】")
    if char_violations:
        print(f"  违规 {len(char_violations)} 项：")
        for v in char_violations:
            print(f"    [{v['severity']}] {v['description']}（{v['location']}）")
            print(f"      → 建议：{v['suggestion']}")
    else:
        print("  未检测到违规")

    total_blocking = (
        sum(1 for v in foreshadow_violations if v["severity"] == "blocking")
        + sum(1 for v in conflict_violations if v["severity"] == "blocking")
        + sum(1 for v in char_violations if v["severity"] == "blocking")
    )
    print(f"\n{sep} 冷却期检查总结 {sep}")
    print(f"  blocking：{total_blocking} 处")
    print(f"  结论：{'PASS' if total_blocking == 0 else 'FAIL'}")


# =========================================================
# 全书报告
# =========================================================

def scan_book_directory(book_dir):
    """扫描书籍目录，收集章节文件列表。"""
    text_dir = os.path.join(book_dir, "正文")
    if not os.path.isdir(text_dir):
        return []

    chapters = []
    for fname in sorted(os.listdir(text_dir)):
        if fname.endswith(".md") or fname.endswith(".txt"):
            m = CHAPTER_NUM_RE.search(fname)
            if m:
                chap_num = int(m.group(1))
                fpath = os.path.join(text_dir, fname)
                chapters.append((chap_num, fpath))
    chapters.sort(key=lambda x: x[0])
    return chapters


def generate_book_report(book_dir):
    """生成全书速决趋势报告。

    返回报告字典。
    """
    chapters = scan_book_directory(book_dir)
    if not chapters:
        return {"error": "未找到章节文件", "chapters": []}

    results = []
    type_counts = {}
    strength_history = []
    no_strong_hook_streak = 0
    max_no_strong_streak = 0

    for chap_num, fpath in chapters:
        text = _read_file(fpath)
        if not text:
            continue
        result = run_chapter_check(text)
        result["chapter"] = chap_num
        result["file"] = fpath
        results.append(result)

        # 统计各类型
        for issue in result["resolution_issues"]:
            t = issue["type"]
            type_counts[t] = type_counts.get(t, 0) + 1

        # 钩子强度历史
        strength_history.append((chap_num, result["hook_strength"]))

        # 连续无强钩子
        if result["hook_strength"] != "强":
            no_strong_hook_streak += 1
            if no_strong_hook_streak > max_no_strong_streak:
                max_no_strong_streak = no_strong_hook_streak
        else:
            no_strong_hook_streak = 0

    total_blocking = sum(r["total_blocking"] for r in results)
    total_warn = sum(r["total_warn"] for r in results)

    return {
        "total_chapters": len(results),
        "total_blocking": total_blocking,
        "total_warn": total_warn,
        "type_counts": type_counts,
        "strength_history": strength_history,
        "max_no_strong_hook_streak": max_no_strong_streak,
        "chapters": results,
        "passed": total_blocking == 0,
    }


def print_book_report(report):
    """打印全书报告。"""
    sep = "=" * 16
    print(f"\n{sep} 全书速决趋势报告 {sep}")

    if "error" in report:
        print(f"  错误：{report['error']}")
        return

    print(f"\n  总章节数：{report['total_chapters']}")
    print(f"  总 blocking：{report['total_blocking']} 处")
    print(f"  总 warn：{report['total_warn']} 处")

    print("\n【速决类型分布】")
    if report["type_counts"]:
        for t, cnt in sorted(report["type_counts"].items(), key=lambda x: -x[1]):
            label = TYPE_LABELS.get(t, t)
            print(f"  {label}：{cnt} 处")
    else:
        print("  无速决问题")

    print("\n【钩子强度走势】")
    for chap, strength in report["strength_history"]:
        bar = "█" if strength == "强" else ("▓" if strength == "中" else ("░" if strength == "弱" else " "))
        print(f"  第{chap:3d}章 {bar} {strength}")

    print(f"\n  最长连续无强钩子：{report['max_no_strong_hook_streak']} 章")
    if report["max_no_strong_hook_streak"] >= 2:
        print("  [WARN] 连续 2 章以上无强钩子 → 节奏疲软")

    print(f"\n{sep} 全书总结 {sep}")
    print(f"  结论：{'PASS' if report['passed'] else 'FAIL'}")


# =========================================================
# CLI
# =========================================================

def check_volume_pacing_quota(history, max_fast_per_volume=3, max_consecutive_fast=1, min_slow_ratio=0.15):
    """校验卷级快/中/慢节奏配额锁（防止连续快档透支张力或缺少缓冲慢档）。

    Args:
        history: 章节节奏列表，每项为字符串档位 ("slow"|"medium"|"fast")
            或含 "tier" 键的 dict（如 {"chapter": 1, "tier": "fast"}）。
        max_fast_per_volume: 单卷快档章节上限（默认 3）。
        max_consecutive_fast: 连续快档章节上限（默认 1，即快档后必须接慢/中档）。
        min_slow_ratio: 慢档占比下限（默认 0.15；样本 ≥5 章时触发）。

    Returns:
        (passed: bool, violations: list[dict], summary: dict)
    """
    valid = {"slow", "medium", "fast"}
    tiers = []
    for idx, item in enumerate(history or [], 1):
        if isinstance(item, dict):
            ch = item.get("chapter", idx)
            tier = str(item.get("tier", "")).strip().lower()
        else:
            ch = idx
            tier = str(item).strip().lower()
        if tier in valid:
            tiers.append((ch, tier))

    counts = {"slow": 0, "medium": 0, "fast": 0}
    for _, t in tiers:
        counts[t] += 1

    total = len(tiers)
    violations = []

    if counts["fast"] > max_fast_per_volume:
        violations.append({
            "type": "volume_fast_cap",
            "severity": "error",
            "description": f"卷内快档章节 {counts['fast']} 章，超过上限 {max_fast_per_volume} 章",
        })

    run = 0
    for ch, t in tiers:
        if t == "fast":
            run += 1
            if run > max_consecutive_fast:
                violations.append({
                    "type": "consecutive_fast",
                    "severity": "error",
                    "chapter": ch,
                    "description": f"第 {ch} 章连续快档达 {run} 章（上限 {max_consecutive_fast}），须插入慢/中档缓冲",
                })
        else:
            run = 0

    slow_ratio = (counts["slow"] / total) if total else 0.0
    if total >= 5 and slow_ratio < min_slow_ratio:
        violations.append({
            "type": "low_slow_ratio",
            "severity": "warning",
            "description": f"慢档占比 {slow_ratio:.1%}（{counts['slow']}/{total}），低于建议下限 {min_slow_ratio:.0%}",
        })

    has_error = any(v["severity"] == "error" for v in violations)
    summary = {
        "total": total,
        "counts": counts,
        "slow_ratio": round(slow_ratio, 3),
        "max_fast_per_volume": max_fast_per_volume,
        "max_consecutive_fast": max_consecutive_fast,
        "min_slow_ratio": min_slow_ratio,
    }
    return (not has_error), violations, summary
