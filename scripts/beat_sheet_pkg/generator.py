# -*- coding: utf-8 -*-
"""Beat Sheet 生成逻辑与情绪/字数分布检查。"""

import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .constants import BEAT_SHEET_DIR, VERSION
from .io_utils import find_outline_file, read_text, save_json
from .parser import (
    allocate_chars_by_complexity,
    extract_chapter_title,
    extract_pace_level,
    extract_target_chars,
    parse_outline_sections,
)


def cmd_generate(book_dir: Path, chapter: int, args) -> Dict[str, Any]:
    """generate 命令 — 从章纲生成 Beat Sheet。

    流程：
      1. 读取章纲文件
      2. 提取章节标题、目标字数、节奏档位
      3. 解析章纲为结构化段落
      4. 按场景/情绪转折拆分为 Beat
      5. 为每个 Beat 分配目标字数
      6. 生成情绪曲线
      7. 输出 Beat Sheet JSON
    """
    result = {
        "chapter": chapter,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    # Step 1: 查找章纲文件
    outline_path = find_outline_file(book_dir, chapter)
    if not outline_path:
        result["ok"] = False
        result["error"] = f"未找到第{chapter}章章纲文件（期望路径：大纲/章纲_第{chapter:03d}章.md）"
        return result

    outline_text = read_text(outline_path)
    if not outline_text:
        result["ok"] = False
        result["error"] = f"章纲文件为空：{outline_path}"
        return result

    result["outline_file"] = str(outline_path)

    # Step 2: 提取元信息
    title = extract_chapter_title(outline_text)
    if not title:
        # 从文件名提取
        match = re.search(r"第\d+章_(.+?)(?:\.md)?$", outline_path.stem)
        if match:
            title = match.group(1)
        else:
            title = f"第{chapter}章"

    target_chars = extract_target_chars(outline_text)
    pace_level = extract_pace_level(outline_text)

    # Step 3: 解析章纲段落
    sections = parse_outline_sections(outline_text)
    if not sections:
        result["ok"] = False
        result["error"] = "章纲解析失败：未能识别任何场景/情节点"
        return result

    result["raw_sections"] = len(sections)

    # Step 4: 分配字数
    allocations = allocate_chars_by_complexity(target_chars, sections)

    # Step 5: 构建 Beat 列表
    beats = []
    emotion_curve = []
    for i, (sec, alloc) in enumerate(zip(sections, allocations)):
        beat_id = i + 1

        # 确定 Beat 名称
        name = _generate_beat_name(sec, beat_id, len(sections))

        # 情绪：优先从段提取，否则从曲线推断
        if sec.get("emotion"):
            emotion = sec["emotion"][0]
        elif emotion_curve:
            emotion = _infer_next_emotion(emotion_curve[-1], beat_id, len(sections))
        else:
            emotion = "平静"

        emotion_curve.append(emotion)

        # 场景类型
        scene_type = sec.get("scene_type", "场景")

        # 关键元素
        key_elements = list(set(sec.get("elements", [])))[:5]

        # 钩子：从段末提取或生成默认
        hook = _extract_hook(sec, beat_id, len(sections))

        # 章纲引用（取段首行作为引用）
        outline_ref = sec.get("text", "")[:80]

        beat = {
            "id": beat_id,
            "name": name,
            "scene_type": scene_type,
            "emotion": emotion,
            "target_chars": alloc,
            "key_elements": key_elements,
            "hook": hook,
            "outline_ref": outline_ref,
        }
        beats.append(beat)

    # Step 6: 情绪曲线连贯性校验
    emotion_flow = _check_emotion_flow(emotion_curve)

    # Step 7: 构建 Beat Sheet
    beat_sheet = {
        "version": VERSION,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "chapter": chapter,
        "title": title,
        "outline_file": str(outline_path.relative_to(book_dir)) if outline_path.is_relative_to(book_dir) else outline_path.name,
        "pace_level": pace_level,
        "total_beats": len(beats),
        "target_chars": target_chars,
        "beats": beats,
        "emotion_curve": emotion_curve,
        "validation": {
            "total_coverage": 1.0,
            "char_distribution": _check_char_distribution(beats, target_chars),
            "emotion_flow": emotion_flow,
        },
    }

    # 保存 Beat Sheet
    output_dir = book_dir / BEAT_SHEET_DIR
    output_path = output_dir / f"beat_ch{chapter:03d}.json"
    saved = save_json(output_path, beat_sheet)

    result["ok"] = saved
    result["beat_sheet"] = beat_sheet
    result["output_file"] = str(output_path)
    result["total_beats"] = len(beats)
    result["target_chars"] = target_chars

    return result

def _generate_beat_name(sec: Dict[str, Any], beat_id: int, total_beats: int) -> str:
    """为 Beat 生成名称。

    清理规则：
      - 去除 markdown 标题前缀（## / ###）
      - 去除"章纲"、"场景切换"、"视角切换"等元信息前缀
      - 去除"大纲/章纲_xxx.md"等路径引用
      - 提取实际场景描述或动作内容
    """
    text = sec.get("text", "")
    elements = sec.get("elements", [])
    emotions = sec.get("emotion", [])
    scene_type = sec.get("scene_type", "")

    # 尝试从段首行提取动作描述
    first_line = text.split("\n")[0] if text else ""

    # 清理前缀：去除 markdown 标题符号、列表符号、元信息前缀
    first_line = re.sub(r"^#{1,6}\s*", "", first_line)  # ## 标题
    first_line = re.sub(r"^[-*]\s*", "", first_line)    # - 列表
    # 去除"场景切换："、"视角切换："等元信息前缀，保留后面的内容
    first_line = re.sub(r"^(场景|视角|时间|地点)[切换转]*[：:]\s*", "", first_line)
    # 去除"章纲："等引用前缀
    first_line = re.sub(r"^章纲[：:]\s*", "", first_line)
    # 去除文件路径
    first_line = re.sub(r"大纲[/\\]章纲[^\s]*\.md\s*", "", first_line)
    # 去除"场景一："、"场景二："等编号
    first_line = re.sub(r"^场景[一二三四五六七八九十\d]+[：:]\s*", "", first_line)
    first_line = first_line.strip()

    # 如果首行太短或为空，尝试第二行
    if len(first_line) < 2:
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        for line in lines[1:3]:
            cleaned = re.sub(r"^[-*#]+\s*", "", line)
            cleaned = re.sub(r"^(场景|视角|时间|地点)[切换转]*[：:]\s*", "", cleaned)
            cleaned = cleaned.strip()
            if len(cleaned) >= 2:
                first_line = cleaned
                break

    # 截断过长的首行（取第一个完整句子或前 20 字）
    if len(first_line) > 20:
        # 尝试在标点处截断
        for sep in ["。", "，", "；", "、", " "]:
            idx = first_line.find(sep)
            if 2 <= idx <= 20:
                first_line = first_line[:idx]
                break
        else:
            first_line = first_line[:20]

    # 根据位置确定前缀
    if beat_id == 1:
        prefix = "开场"
    elif beat_id == total_beats:
        prefix = "结尾"
    else:
        prefix = f"发展{beat_id - 1}"

    # 组合名称
    if first_line and len(first_line) >= 2:
        return f"{prefix}：{first_line}"
    elif elements:
        return f"{prefix}：{elements[0]}"
    elif emotions:
        return f"{prefix}：{emotions[0]}段"
    elif scene_type:
        return f"{prefix}：{scene_type}场景"
    else:
        return f"{prefix}"

def _extract_hook(sec: Dict[str, Any], beat_id: int, total_beats: int) -> str:
    """从段中提取钩子（Beat 末尾留什么）。"""
    text = sec.get("text", "")

    # 尝试匹配"钩子"相关标记
    match = re.search(r"钩子[：:]\s*(.+?)(?:\n|$)", text)
    if match:
        return match.group(1).strip()

    # 从段末提取悬念句
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if lines:
        last_line = lines[-1]
        # 去掉编号前缀
        last_line = re.sub(r"^[-*]\s*", "", last_line)
        if len(last_line) <= 30 and re.search(r"[？?!！]", last_line):
            return last_line

    # 默认钩子
    if beat_id == total_beats:
        return "章尾钩子，引出下一章悬念"
    elif beat_id == 1:
        return "章首钩子，建立读者兴趣"
    else:
        return ""

def _infer_next_emotion(prev_emotion: str, beat_id: int, total_beats: int) -> str:
    """推断下一个情绪值。"""
    # 简单的渐进模型：情绪随着 Beat 递进
    calm_emotions = {"平静", "安宁", "温馨", "温暖", "温情"}
    rising_emotions = {"紧张", "焦虑", "恐惧", "愤怒", "警惕", "杀意"}
    peak_emotions = {"爆发", "震惊", "绝望"}
    falling_emotions = {"释放", "感动", "悲伤", "悬念", "疑惑"}

    if prev_emotion in calm_emotions:
        if beat_id <= total_beats // 2:
            return "紧张"
        else:
            return "释放"
    elif prev_emotion in rising_emotions:
        if beat_id < total_beats:
            return "爆发"
        else:
            return "悬念"
    elif prev_emotion in peak_emotions:
        return "回落"
    else:
        return "转折"

def _check_emotion_flow(curve: List[str]) -> str:
    """检查情绪曲线的连贯性。"""
    if len(curve) <= 1:
        return "smooth"

    calm = {"平静", "安宁", "温馨", "温暖", "温情"}
    intense = {"爆发", "震惊", "绝望", "愤怒", "恐惧"}
    negative = {"紧张", "焦虑", "悲伤", "压抑", "杀意", "警惕"}

    abrupt_count = 0
    for i in range(1, len(curve)):
        prev = curve[i - 1]
        curr = curve[i]
        # 从平静直接跳到爆发 = 突变
        if prev in calm and curr in intense:
            abrupt_count += 1
        # 从爆发直接跳回平静 = 突变
        elif prev in intense and curr in calm:
            abrupt_count += 1

    if abrupt_count == 0:
        return "smooth"
    elif abrupt_count == 1:
        return "acceptable"  # 一个转折可以接受
    else:
        return "abrupt"

def _check_char_distribution(beats: List[Dict], target_chars: int) -> str:
    """检查字数分布是否均衡。"""
    if not beats:
        return "unknown"

    chars = [b["target_chars"] for b in beats]
    avg = sum(chars) / len(chars)
    max_dev = max(abs(c - avg) / avg for c in chars) if avg > 0 else 0

    if max_dev <= 0.2:
        return "balanced"
    elif max_dev <= 0.4:
        return "moderate"
    else:
        return "uneven"
