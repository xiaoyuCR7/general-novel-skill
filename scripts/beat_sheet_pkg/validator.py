# -*- coding: utf-8 -*-
"""合成稿与 Beat Sheet 的覆盖度、字数分布与情绪曲线校验。"""

import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .constants import BEAT_SHEET_DIR
from .io_utils import (
    count_chinese_chars,
    find_manuscript_file,
    load_json,
    read_text,
    save_json,
)
from .parser import extract_emotion_from_text


def cmd_validate(book_dir: Path, chapter: int, args) -> Dict[str, Any]:
    """validate 命令 — 校验合成稿与 Beat Sheet 的一致性。

    检查项：
      1. Beat 覆盖度：每个 Beat 是否在正文中有对应内容
      2. 字数分布：各 Beat 实际字数 vs 目标字数
      3. 情绪曲线连贯性：相邻 Beat 情绪是否合理衔接

    读取合成稿（正文文件）和 Beat Sheet JSON，输出校验报告。
    """
    result = {
        "chapter": chapter,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    # 读取 Beat Sheet
    beat_sheet_path = book_dir / BEAT_SHEET_DIR / f"beat_ch{chapter:03d}.json"
    beat_sheet = load_json(beat_sheet_path)
    if not beat_sheet:
        result["ok"] = False
        result["error"] = f"未找到 Beat Sheet：{beat_sheet_path}。请先执行 generate 命令。"
        return result

    # 读取合成稿
    manuscript_path = None
    if args.manuscript:
        manuscript_path = Path(args.manuscript)
        if not manuscript_path.is_absolute():
            manuscript_path = book_dir / manuscript_path

    if not manuscript_path or not manuscript_path.exists():
        # 尝试自动查找
        manuscript_path = find_manuscript_file(book_dir, chapter)

    if not manuscript_path:
        result["ok"] = False
        result["error"] = f"未找到第{chapter}章正文文件。请通过 --manuscript 指定路径。"
        return result

    manuscript_text = read_text(manuscript_path)
    if not manuscript_text:
        result["ok"] = False
        result["error"] = f"正文文件为空：{manuscript_path}"
        return result

    result["manuscript_file"] = str(manuscript_path)
    result["manuscript_chars"] = len(manuscript_text)
    result["manuscript_chinese_chars"] = count_chinese_chars(manuscript_text)

    # Step 1: Beat 覆盖度检查
    coverage_report = _check_beat_coverage(beat_sheet, manuscript_text)
    result["coverage"] = coverage_report

    # Step 2: 字数分布检查
    char_report = _check_char_distribution_validation(beat_sheet, manuscript_text)
    result["char_distribution"] = char_report

    # Step 3: 情绪曲线连贯性检查
    emotion_report = _check_emotion_curve_validation(beat_sheet, manuscript_text)
    result["emotion_curve_check"] = emotion_report

    # 汇总
    all_warnings = (
        coverage_report.get("warnings", [])
        + char_report.get("warnings", [])
        + emotion_report.get("warnings", [])
    )
    total_coverage = coverage_report.get("coverage_ratio", 0.0)

    # 更新 Beat Sheet 中的 validation 字段
    beat_sheet["validation"] = {
        "total_coverage": total_coverage,
        "char_distribution": char_report.get("status", "unknown"),
        "emotion_flow": emotion_report.get("status", "unknown"),
        "validated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "manuscript_file": str(manuscript_path.relative_to(book_dir)) if manuscript_path.is_relative_to(book_dir) else manuscript_path.name,
        "beat_details": char_report.get("beat_details", []),
    }

    # 保存更新后的 Beat Sheet
    save_json(beat_sheet_path, beat_sheet)

    result["ok"] = True
    result["total_coverage"] = total_coverage
    result["warnings"] = all_warnings
    result["warning_count"] = len(all_warnings)
    result["updated_beat_sheet"] = str(beat_sheet_path)

    return result

def _check_beat_coverage(beat_sheet: Dict, manuscript_text: str) -> Dict[str, Any]:
    """检查每个 Beat 是否在正文中有对应内容。"""
    beats = beat_sheet.get("beats", [])
    total = len(beats)
    covered = 0
    warnings = []
    details = []

    for beat in beats:
        beat_id = beat["id"]
        keywords = _extract_match_keywords(beat)

        if not keywords:
            # 无关键词可匹配，标记为未验证
            details.append({
                "beat_id": beat_id,
                "status": "unverifiable",
                "message": "无匹配关键词",
            })
            continue

        matched = 0
        matched_keywords = []
        for kw in keywords:
            if kw in manuscript_text:
                matched += 1
                matched_keywords.append(kw)

        # 至少匹配一个关键词视为覆盖
        if matched > 0:
            covered += 1
            status = "covered"
        else:
            status = "missing"
            warnings.append(
                f"Beat {beat_id}「{beat['name']}」未在正文中找到对应内容 "
                f"（关键词：{', '.join(keywords[:3])}）"
            )

        details.append({
            "beat_id": beat_id,
            "status": status,
            "matched_keywords": matched_keywords,
            "total_keywords": len(keywords),
        })

    coverage_ratio = covered / total if total > 0 else 0.0

    return {
        "covered": covered,
        "total": total,
        "coverage_ratio": round(coverage_ratio, 2),
        "details": details,
        "warnings": warnings,
    }

def _extract_match_keywords(beat: Dict) -> List[str]:
    """从 Beat 信息中提取用于匹配正文的关键词。"""
    keywords = []
    seen = set()

    # 从 key_elements 提取
    for elem in beat.get("key_elements", []):
        if elem not in seen and len(elem) >= 2:
            keywords.append(elem)
            seen.add(elem)

    # 从 name 提取角色名/地名
    name = beat.get("name", "")
    for word in re.findall(r"[：:]([^\s：:]+)", name):
        word = word.strip()
        if word not in seen and len(word) >= 2:
            keywords.append(word)
            seen.add(word)

    # 从 outline_ref 提取
    outline_ref = beat.get("outline_ref", "")
    # 提取引号内的内容
    for quoted in re.findall(r"[「""](.+?)[」""]", outline_ref):
        if quoted not in seen and len(quoted) >= 2:
            keywords.append(quoted)
            seen.add(quoted)

    return keywords

def _check_char_distribution_validation(
    beat_sheet: Dict,
    manuscript_text: str,
) -> Dict[str, Any]:
    """检查各 Beat 实际字数 vs 目标字数。"""
    beats = beat_sheet.get("beats", [])
    warnings = []
    details = []

    total_target = sum(b["target_chars"] for b in beats)
    total_actual = count_chinese_chars(manuscript_text)

    # 按 Beat 顺序将正文分段，通过关键词定位
    beat_segments = _segment_manuscript_by_beats(beats, manuscript_text)

    for beat in beats:
        beat_id = beat["id"]
        target = beat["target_chars"]
        actual = beat_segments.get(beat_id, 0)

        if target > 0:
            deviation = (actual - target) / target
        else:
            deviation = 0.0

        detail = {
            "beat_id": beat_id,
            "name": beat.get("name", ""),
            "target_chars": target,
            "actual_chars": actual,
            "deviation": round(deviation, 2),
        }

        if abs(deviation) > 0.3:
            direction = "超出" if deviation > 0 else "不足"
            warnings.append(
                f"Beat {beat_id}「{beat.get('name', '')}」字数{direction} {abs(deviation)*100:.0f}% "
                f"（目标：{target}，实际：{actual}）"
            )
            detail["status"] = "warning"
        else:
            detail["status"] = "ok"

        details.append(detail)

    overall_deviation = (total_actual - total_target) / total_target if total_target > 0 else 0.0

    if abs(overall_deviation) > 0.2:
        status = "overall_warning"
    elif warnings:
        status = "partial_warning"
    else:
        status = "balanced"

    return {
        "total_target": total_target,
        "total_actual": total_actual,
        "overall_deviation": round(overall_deviation, 2),
        "status": status,
        "beat_details": details,
        "warnings": warnings,
    }

def _segment_manuscript_by_beats(
    beats: List[Dict],
    manuscript_text: str,
) -> Dict[int, int]:
    """将正文按 Beat 关键词分段，统计各段字数。

    使用简单的关键词定位 + 均分策略：
      1. 按 Beat 顺序在正文中查找关键词出现位置
      2. 两个相邻 Beat 关键词之间的文本 = 前一个 Beat 的内容
      3. 最后一个关键词到文末 = 最后一个 Beat 的内容
    """
    if not beats:
        return {}

    lines = manuscript_text.split("\n")
    n_lines = len(lines)

    # 为每个 Beat 找到最早出现的关键词位置（行号）
    beat_positions = {}  # beat_id -> first matching line number
    for beat in beats:
        keywords = _extract_match_keywords(beat)
        earliest_line = n_lines
        for kw in keywords:
            for i, line in enumerate(lines):
                if kw in line and i < earliest_line:
                    earliest_line = i
                    break
            if earliest_line < n_lines:
                break
        if earliest_line < n_lines:
            beat_positions[beat["id"]] = earliest_line

    if len(beat_positions) < 2:
        # 关键词匹配不足，均分
        total_chars = count_chinese_chars(manuscript_text)
        n = len(beats)
        per_beat = total_chars // n
        result = {}
        for i, beat in enumerate(beats):
            result[beat["id"]] = per_beat
        # 余数分配给最后一个
        if n > 0:
            result[beats[-1]["id"]] += total_chars - per_beat * n
        return result

    # 按行号排序
    sorted_positions = sorted(beat_positions.items(), key=lambda x: x[1])

    result = {}
    for idx, (beat_id, start_line) in enumerate(sorted_positions):
        if idx + 1 < len(sorted_positions):
            end_line = sorted_positions[idx + 1][1]
        else:
            end_line = n_lines

        segment = "\n".join(lines[start_line:end_line])
        result[beat_id] = count_chinese_chars(segment)

    # 未匹配到位置的 Beat 按均分估算
    matched_ids = set(result.keys())
    unmatched = [b for b in beats if b["id"] not in matched_ids]
    if unmatched:
        remaining_chars = sum(result.values())
        # 未匹配 Beat 分配 0，靠字数偏差标记
        for b in unmatched:
            result[b["id"]] = 0

    return result

def _check_emotion_curve_validation(
    beat_sheet: Dict,
    manuscript_text: str,
) -> Dict[str, Any]:
    """检查情绪曲线连贯性。"""
    emotion_curve = beat_sheet.get("emotion_curve", [])
    warnings = []

    if len(emotion_curve) <= 1:
        return {
            "status": "smooth",
            "curve": emotion_curve,
            "warnings": [],
        }

    calm = {"平静", "安宁", "温馨", "温暖", "温情"}
    intense = {"爆发", "震惊", "绝望", "愤怒", "恐惧", "杀意"}

    transitions = []
    for i in range(1, len(emotion_curve)):
        prev = emotion_curve[i - 1]
        curr = emotion_curve[i]
        is_abrupt = False

        if prev in calm and curr in intense:
            is_abrupt = True
            warnings.append(
                f"情绪突变：Beat {i} 从「{prev}」跳到「{curr}」，建议添加过渡"
            )
        elif prev in intense and curr in calm:
            is_abrupt = True
            warnings.append(
                f"情绪突变：Beat {i} 从「{prev}」跳到「{curr}」，建议添加缓冲"
            )

        transitions.append({
            "from": prev,
            "to": curr,
            "abrupt": is_abrupt,
        })

    # 检查正文中的情绪标记是否与 Beat Sheet 一致
    text_emotions = extract_emotion_from_text(manuscript_text)
    # 只做信息性报告，不作为校验失败条件
    detected_set = set(text_emotions)
    expected_set = set(emotion_curve)
    missing_in_text = expected_set - detected_set

    if missing_in_text:
        warnings.append(
            f"情绪「{', '.join(missing_in_text)}」在 Beat Sheet 中标注但正文中未明显体现（仅供参考）"
        )

    status = "smooth" if not warnings else ("acceptable" if len(warnings) <= 2 else "abrupt")

    return {
        "status": status,
        "curve": emotion_curve,
        "transitions": transitions,
        "text_detected_emotions": text_emotions,
        "warnings": warnings,
    }
