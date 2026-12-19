# -*- coding: utf-8 -*-
"""章纲解析、情绪/场景识别与字数分配模块。"""

import re
from typing import Any, Dict, List, Optional, Tuple

from .constants import EMOTION_KEYWORDS, SCENE_BREAK_MARKERS, SCENE_TYPE_KEYWORDS


def extract_emotion_from_text(text: str) -> List[str]:
    """从文本中提取情绪标记。"""
    found = []
    seen = set()
    for keyword, emotion in EMOTION_KEYWORDS.items():
        if keyword in text and emotion not in seen:
            found.append(emotion)
            seen.add(emotion)
    return found

def extract_scene_type_from_text(text: str) -> str:
    """从文本中判断主要场景类型。"""
    type_counts = {}
    for keyword, scene_type in SCENE_TYPE_KEYWORDS.items():
        count = text.count(keyword)
        if count > 0:
            type_counts[scene_type] = type_counts.get(scene_type, 0) + count
    if not type_counts:
        return "场景"
    return max(type_counts, key=type_counts.get)

def extract_chapter_title(outline_text: str) -> str:
    """从章纲中提取章节标题。

    优先级：
      1. 第一行 `# 第N章 标题` 或 `# 标题`
      2. `- 标题：xxx` 元信息行
      3. `标题：xxx` 行
    """
    # 尝试从第一行 # 标题 提取
    first_line = outline_text.strip().split("\n")[0].strip()
    match = re.match(r"^#\s*第\d+章\s*(.+?)\s*$", first_line)
    if match:
        title = match.group(1).strip()
        if title:
            return title
    match = re.match(r"^#\s*(.+?)\s*$", first_line)
    if match:
        title = match.group(1).strip()
        # 排除 "Beat Sheet" 等无关标题
        if title and "beat sheet" not in title.lower():
            return title
    # 回退：从元信息行提取
    match = re.search(r"^-\s*标题[：:]\s*(.+?)(?:\n|$)", outline_text, re.MULTILINE)
    if match:
        return match.group(1).strip()
    match = re.search(r"标题[：:]\s*(.+?)(?:\n|$)", outline_text)
    if match:
        return match.group(1).strip()
    return ""

def extract_target_chars(outline_text: str) -> int:
    """从章纲中提取目标字数。"""
    # 匹配 "字数预算：2000-3000字" 或 "目标字数：3000字"
    for pattern in [
        r"字数预算[：:]\s*(\d+)\s*[-—~]\s*(\d+)",
        r"目标字数[：:]\s*(\d+)",
        r"全章字数预算[：:]\s*(\d+)\s*[-—~]\s*(\d+)",
        r"(\d+)\s*[-—~]\s*(\d+)\s*字",
    ]:
        match = re.search(pattern, outline_text)
        if match:
            try:
                low = int(match.group(1))
                high = int(match.group(2))
                return (low + high) // 2
            except (IndexError, ValueError):
                try:
                    return int(match.group(1))
                except (IndexError, ValueError):
                    pass
    return 3000  # 默认值

def extract_pace_level(outline_text: str) -> str:
    """从章纲中提取节奏档位。"""
    match = re.search(r"节奏档位[：:]\s*(慢|中|快)", outline_text)
    if match:
        return match.group(1)
    return "中"

def detect_scene_breaks(outline_text: str) -> List[Tuple[int, str, str]]:
    """检测章纲中的场景/时间/视角转换点。

    Returns:
        列表，每项为 (行号, 行内容, 匹配的标记)
    """
    breaks = []
    for i, line in enumerate(outline_text.split("\n")):
        for marker in SCENE_BREAK_MARKERS:
            m = re.search(marker, line)
            if m:
                breaks.append((i, line.strip(), m.group()))
                break
    return breaks

def parse_outline_sections(outline_text: str) -> List[Dict[str, Any]]:
    """解析章纲为结构化的段落/场景列表。

    按以下规则拆分：
      1. 场景转换标记
      2. ## 级标题
      3. - 列表项中的场景描述

    Returns:
        段落列表，每项包含 text, line_start, elements, emotion, scene_type
    """
    sections = []
    lines = outline_text.split("\n")

    # 找到 Beat 清单区域之后的内容（如果有的话）
    in_beat_list = False
    beat_list_end = len(lines)
    for i, line in enumerate(lines):
        if re.match(r"^##\s*Beat\s*清单", line):
            in_beat_list = True
        if in_beat_list and line.startswith("## ") and "Beat 清单" not in line:
            beat_list_end = i
            in_beat_list = False
            break

    # 找节奏预检区域
    in_rhythm = False
    rhythm_start = len(lines)
    for i, line in enumerate(lines):
        if re.match(r"^##\s*节奏预检", line):
            rhythm_start = i
            break

    # 有效内容范围：跳过 Beat 清单和节奏预检
    valid_start = 0
    # 跳过文件头（标题、元信息行）
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith("- 章") or stripped.startswith("- 节奏"):
            continue
        valid_start = i
        break

    effective_lines = lines[valid_start:beat_list_end]

    # 按场景转换拆分
    current_section = {"text_lines": [], "line_start": valid_start}
    sections_accum = []

    for i, line in enumerate(effective_lines):
        stripped = line.strip()
        is_break = False

        # 检查是否是场景转换标记
        for marker in SCENE_BREAK_MARKERS:
            if re.search(marker, stripped):
                is_break = True
                break

        # ## 级标题也算新场景
        if re.match(r"^##\s+", stripped) and not re.match(r"^##\s*(Beat 清单|节奏预检)", stripped):
            is_break = True

        if is_break and current_section["text_lines"]:
            # 保存当前段
            text = "\n".join(current_section["text_lines"]).strip()
            if text:
                sections_accum.append({
                    "text": text,
                    "line_start": current_section["line_start"],
                })
            current_section = {"text_lines": [], "line_start": valid_start + i}

        if stripped:  # 跳过空行
            current_section["text_lines"].append(stripped)

    # 保存最后一段
    if current_section["text_lines"]:
        text = "\n".join(current_section["text_lines"]).strip()
        if text:
            sections_accum.append({
                "text": text,
                "line_start": current_section["line_start"],
            })

    # 如果拆分太少，尝试按 - 列表项拆分
    if len(sections_accum) <= 1:
        sections_accum = []
        for i, line in enumerate(effective_lines):
            stripped = line.strip()
            if stripped.startswith("- ") and not stripped.startswith("- 章") and not stripped.startswith("- 节奏"):
                sections_accum.append({
                    "text": stripped[2:].strip(),
                    "line_start": valid_start + i,
                })

    # 为每段提取元信息
    for sec in sections_accum:
        text = sec["text"]
        sec["emotion"] = extract_emotion_from_text(text)
        sec["scene_type"] = extract_scene_type_from_text(text)
        sec["elements"] = extract_key_elements(text)

    return sections_accum

def extract_key_elements(text: str) -> List[str]:
    """从文本中提取关键元素（角色名、地点名等）。

    简单规则：提取加粗文本和中文人名/地名模式。
    """
    elements = []
    seen = set()

    # 提取加粗文本
    bolds = re.findall(r"\*\*([^*]+)\*\*", text)
    for b in bolds:
        b = b.strip()
        if len(b) <= 10 and b not in seen:
            elements.append(b)
            seen.add(b)

    # 提取「」中的内容
    brackets = re.findall(r"「([^」]+)」", text)
    for b in brackets:
        b = b.strip()
        if len(b) <= 10 and b not in seen:
            elements.append(b)
            seen.add(b)

    # 提取"出场人物"后的内容
    match = re.search(r"出场人物[：:]\s*([^\n]+)", text)
    if match:
        for name in re.split(r"[,，、;；]", match.group(1)):
            name = name.strip()
            if name and name not in seen:
                elements.append(name)
                seen.add(name)

    return elements

def allocate_chars_by_complexity(
    total_chars: int,
    sections: List[Dict[str, Any]],
) -> List[int]:
    """按场景复杂度加权分配目标字数。

    复杂度因素：
      - 文本长度（章纲中描述越长，场景越复杂）
      - 情绪种类（情绪变化多 = 更复杂）
      - 关键元素数量
      - 场景类型（对话通常比纯描写需要更多字数展开）
    """
    if not sections:
        return []

    n = len(sections)
    weights = []
    for sec in sections:
        w = 1.0
        # 文本长度权重
        text_len = len(sec.get("text", ""))
        w += text_len / 200.0
        # 情绪复杂度
        w += len(sec.get("emotion", [])) * 0.5
        # 关键元素数量
        w += len(sec.get("elements", [])) * 0.3
        # 场景类型权重
        st = sec.get("scene_type", "")
        if st == "对话":
            w += 0.5
        elif st == "动作":
            w += 0.8
        elif st == "心理":
            w += 0.3
        weights.append(max(w, 0.5))

    total_weight = sum(weights)

    # 限制 Beat 数量：3-7 个
    if n < 3:
        # 如果拆分太少，不强制增加——保持已识别的场景
        pass
    elif n > 7:
        # 合并权重最低的相邻 Beat
        while n > 7:
            min_idx = 0
            min_w = weights[0] + weights[1]
            for i in range(1, n - 1):
                combined = weights[i] + weights[i + 1]
                if combined < min_w:
                    min_w = combined
                    min_idx = i
            # 合并
            weights[min_idx] += weights[min_idx + 1]
            sections[min_idx]["text"] += "\n" + sections[min_idx + 1]["text"]
            sections[min_idx]["emotion"].extend(sections[min_idx + 1].get("emotion", []))
            sections[min_idx]["elements"].extend(sections[min_idx + 1].get("elements", []))
            del weights[min_idx + 1]
            del sections[min_idx + 1]
            n -= 1

    # 分配字数
    allocations = []
    for i, w in enumerate(weights):
        allocated = int(total_chars * w / sum(weights))
        # 确保每个 Beat 至少 200 字
        allocated = max(allocated, 200)
        allocations.append(allocated)

    # 校正总和（四舍五入可能导致偏差）
    diff = total_chars - sum(allocations)
    if diff != 0:
        # 按权重比例分配偏差
        idx = 0
        remaining = abs(diff)
        step = 1 if diff > 0 else -1
        while remaining > 0:
            allocations[idx] += step
            remaining -= 1
            idx = (idx + 1) % len(allocations)

    return allocations
