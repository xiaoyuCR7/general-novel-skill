# -*- coding: utf-8 -*-
"""analyzers.py — 八维内容扩充策略分析函数。"""

import re
from typing import Any, Dict, List

from .constants import (
    ACTION_KEYWORDS,
    FORESHADOWING_KEYWORDS,
    MIN_DIALOGUE_RATIO,
    PSYCH_KEYWORDS,
    QUOTE_PATTERN,
    SCENE_KEYWORDS,
    SENSE_KEYWORDS,
    TRANSITION_MARKERS,
    WORLDBUILDING_KEYWORDS,
)
from .text_utils import (
    calculate_dialogue_ratio,
    count_chars,
    extract_dialogues,
)

def analyze_scene_depth(paragraphs: List[str]) -> Dict[str, Any]:
    """分析场景描写深度（策略1：场景扩充）"""
    scene_count = 0
    scene_paragraphs = []
    for i, p in enumerate(paragraphs):
        if any(kw in p for kw in SCENE_KEYWORDS):
            scene_count += 1
            scene_paragraphs.append(i)

    total_paras = len(paragraphs)
    ratio = scene_count / total_paras if total_paras > 0 else 0

    return {
        "scene_paragraph_count": scene_count,
        "total_paragraphs": total_paras,
        "scene_ratio": round(ratio, 3),
        "scene_paragraph_indices": scene_paragraphs,
        "needs_expansion": ratio < 0.15,
        "expansion_potential": "high" if ratio < 0.10 else "medium" if ratio < 0.15 else "low",
    }


def analyze_dialogue_quality(text: str, paragraphs: List[str]) -> Dict[str, Any]:
    """分析对话质量（策略2：对话丰富）"""
    dialogues = extract_dialogues(text)
    dialogue_ratio = calculate_dialogue_ratio(text)

    # 统计对话长度分布
    dialogue_lengths = [count_chars(d) for d in dialogues]
    short_dialogues = sum(1 for l in dialogue_lengths if l < 10)
    medium_dialogues = sum(1 for l in dialogue_lengths if 10 <= l <= 30)
    long_dialogues = sum(1 for l in dialogue_lengths if l > 30)

    # 检查对话是否有动作垫底
    action_cues = ["手", "眼", "身", "头", "脚步", "转", "抬", "放"]
    dialogues_with_action = 0
    for i, p in enumerate(paragraphs):
        if re.search(QUOTE_PATTERN, p):
            prev_has_action = i > 0 and any(kw in paragraphs[i-1] for kw in action_cues)
            curr_has_action = any(kw in p for kw in action_cues)
            if prev_has_action or curr_has_action:
                dialogues_with_action += 1

    return {
        "dialogue_count": len(dialogues),
        "dialogue_ratio": round(dialogue_ratio, 3),
        "short_dialogues": short_dialogues,
        "medium_dialogues": medium_dialogues,
        "long_dialogues": long_dialogues,
        "dialogues_with_action": dialogues_with_action,
        "needs_enrichment": dialogue_ratio < MIN_DIALOGUE_RATIO,
        "expansion_potential": "high" if dialogue_ratio < 0.15 else "medium" if dialogue_ratio < MIN_DIALOGUE_RATIO else "low",
    }


def analyze_psychological_depth(paragraphs: List[str]) -> Dict[str, Any]:
    """分析心理描写深度（策略3：心理深度）"""
    psych_count = 0
    psych_paragraphs = []
    for i, p in enumerate(paragraphs):
        if any(kw in p for kw in PSYCH_KEYWORDS):
            psych_count += 1
            psych_paragraphs.append(i)

    total = len(paragraphs)
    ratio = psych_count / total if total > 0 else 0

    # 检查是否有"直接告知"情绪词（应该用动作替代）
    emotion_direct = 0
    emotion_words = ["紧张", "害怕", "愤怒", "悲伤", "高兴", "兴奋", "失望", "绝望"]
    body_cues = ["手", "眼", "脸", "身体", "声音", "呼吸", "脚步"]
    direct_emotion_positions = []
    for i, p in enumerate(paragraphs):
        for ew in emotion_words:
            if ew in p and not any(kw in p for kw in body_cues):
                emotion_direct += 1
                direct_emotion_positions.append(i)
                break

    return {
        "psych_paragraph_count": psych_count,
        "total_paragraphs": total,
        "psych_ratio": round(ratio, 3),
        "psych_paragraph_indices": psych_paragraphs,
        "direct_emotion_count": emotion_direct,
        "direct_emotion_positions": direct_emotion_positions,
        "needs_deepening": ratio < 0.10 or emotion_direct > 3,
        "expansion_potential": "high" if ratio < 0.05 else "medium" if ratio < 0.10 else "low",
    }


def analyze_action_detail(paragraphs: List[str]) -> Dict[str, Any]:
    """分析动作描写细节（策略4：动作细节）"""
    action_paragraphs = []
    for i, p in enumerate(paragraphs):
        action_count = sum(1 for kw in ACTION_KEYWORDS if kw in p)
        if action_count >= 2:
            action_paragraphs.append(i)

    # 检查动作段是否过短
    short_action_paras = 0
    for i in action_paragraphs:
        if count_chars(paragraphs[i]) < 50:
            short_action_paras += 1

    return {
        "action_paragraph_count": len(action_paragraphs),
        "action_paragraph_indices": action_paragraphs,
        "short_action_paragraphs": short_action_paras,
        "needs_detailing": short_action_paras > 0,
        "expansion_potential": "high" if short_action_paras > 2 else "medium" if short_action_paras > 0 else "low",
    }


def analyze_transitions(paragraphs: List[str]) -> Dict[str, Any]:
    """分析场景过渡（策略5：过渡润滑）"""
    abrupt_transitions = []
    for i in range(1, len(paragraphs)):
        prev = paragraphs[i-1]
        curr = paragraphs[i]
        # 检查是否有过渡标记且前段过短（突兀切换的信号）
        has_transition = any(m in curr[:20] for m in TRANSITION_MARKERS)
        if has_transition and count_chars(prev) < 50:
            abrupt_transitions.append(i)

    return {
        "total_transitions": len(paragraphs) - 1,
        "abrupt_transition_count": len(abrupt_transitions),
        "abrupt_positions": abrupt_transitions,
        "needs_smoothing": len(abrupt_transitions) > 0,
        "expansion_potential": "high" if len(abrupt_transitions) > 2 else "medium" if len(abrupt_transitions) > 0 else "low",
    }


def analyze_worldbuilding(paragraphs: List[str]) -> Dict[str, Any]:
    """分析世界观植入潜力（策略6：世界观植入）

    检测文本中已有设定词密度，以及适合植入设定的空白位置。
    """
    wb_paragraphs = []
    total_mentions = 0
    for i, p in enumerate(paragraphs):
        mentions = sum(p.count(kw) for kw in WORLDBUILDING_KEYWORDS)
        total_mentions += mentions
        if mentions >= 1:
            wb_paragraphs.append(i)

    total = len(paragraphs)
    ratio = len(wb_paragraphs) / total if total > 0 else 0

    # 寻找适合植入设定的"空白"段落：叙事段但缺乏设定信息
    # （不在对话密集段，不在纯动作段，有角色活动但缺少背景）
    implantable_paragraphs = []
    for i, p in enumerate(paragraphs):
        has_dialogue = bool(re.search(QUOTE_PATTERN, p))
        action_count = sum(p.count(kw) for kw in ACTION_KEYWORDS)
        wb_count = sum(p.count(kw) for kw in WORLDBUILDING_KEYWORDS)
        if (not has_dialogue and action_count < 2 and wb_count == 0
                and count_chars(p) >= 30 and i not in wb_paragraphs):
            implantable_paragraphs.append(i)

    return {
        "worldbuilding_paragraph_count": len(wb_paragraphs),
        "worldbuilding_mentions": total_mentions,
        "total_paragraphs": total,
        "worldbuilding_ratio": round(ratio, 3),
        "worldbuilding_paragraph_indices": wb_paragraphs,
        "implantable_paragraph_indices": implantable_paragraphs,
        "implantable_count": len(implantable_paragraphs),
        "needs_embedding": ratio < 0.08 and len(implantable_paragraphs) >= 2,
        "expansion_potential": (
            "high" if len(implantable_paragraphs) >= 4
            else "medium" if len(implantable_paragraphs) >= 2
            else "low"
        ),
    }


def analyze_foreshadowing(paragraphs: List[str]) -> Dict[str, Any]:
    """分析伏笔埋设潜力（策略7：伏笔埋设）

    检测现有伏笔密度，并识别适合埋设新伏笔的关键节点。
    """
    fs_paragraphs = []
    total_mentions = 0
    for i, p in enumerate(paragraphs):
        mentions = sum(p.count(kw) for kw in FORESHADOWING_KEYWORDS)
        total_mentions += mentions
        if mentions >= 1:
            fs_paragraphs.append(i)

    total = len(paragraphs)
    ratio = len(fs_paragraphs) / total if total > 0 else 0

    # 适合埋设伏笔的位置：
    # 1. 章节开头（引入悬念）
    # 2. 场景切换处（新环境的异常感）
    # 3. 章节结尾（留钩子）
    foreshadowing_slots = []
    if total >= 1:
        # 开头第一段
        foreshadowing_slots.append({"position": "opening", "paragraph_index": 0})
    if total >= 3:
        # 中间过渡段附近
        mid = total // 2
        foreshadowing_slots.append({"position": "middle", "paragraph_index": mid})
    if total >= 2:
        # 结尾段
        foreshadowing_slots.append({"position": "ending", "paragraph_index": total - 1})

    return {
        "foreshadowing_paragraph_count": len(fs_paragraphs),
        "foreshadowing_mentions": total_mentions,
        "total_paragraphs": total,
        "foreshadowing_ratio": round(ratio, 3),
        "foreshadowing_paragraph_indices": fs_paragraphs,
        "foreshadowing_slots": foreshadowing_slots,
        "slot_count": len(foreshadowing_slots),
        "needs_foreshadowing": ratio < 0.05,
        "expansion_potential": (
            "high" if ratio < 0.03
            else "medium" if ratio < 0.05
            else "low"
        ),
    }


def analyze_synesthesia(paragraphs: List[str]) -> Dict[str, Any]:
    """分析感官通感潜力（策略8：感官通感）

    检测各感官描写的分布均衡度，找出缺失的感官维度。
    """
    sense_counts = {}
    sense_paragraphs = {}
    for sense, keywords in SENSE_KEYWORDS.items():
        sense_counts[sense] = 0
        sense_paragraphs[sense] = []
        for i, p in enumerate(paragraphs):
            if any(kw in p for kw in keywords):
                sense_counts[sense] += 1
                sense_paragraphs[sense].append(i)

    total = len(paragraphs)

    # 计算感官丰富度（使用的感官种类数）
    active_senses = [s for s, c in sense_counts.items() if c > 0]
    sense_diversity = len(active_senses)

    # 找出薄弱感官（占比最低的2种）
    sense_ratios = {s: (c / total if total > 0 else 0) for s, c in sense_counts.items()}
    sorted_senses = sorted(sense_ratios.items(), key=lambda x: x[1])
    weak_senses = [s for s, r in sorted_senses[:2] if r < 0.05]

    # 通感潜力：是否存在只有单一感官的段落可扩充
    single_sense_paragraphs = []
    for i, p in enumerate(paragraphs):
        active_in_para = sum(1 for s, kws in SENSE_KEYWORDS.items() if any(kw in p for kw in kws))
        if active_in_para == 1 and count_chars(p) >= 40:
            single_sense_paragraphs.append(i)

    return {
        "sense_counts": sense_counts,
        "sense_paragraph_indices": sense_paragraphs,
        "sense_diversity": sense_diversity,
        "active_senses": active_senses,
        "weak_senses": weak_senses,
        "single_sense_paragraphs": single_sense_paragraphs,
        "total_paragraphs": total,
        "needs_enrichment": sense_diversity < 3 or len(weak_senses) >= 2,
        "expansion_potential": (
            "high" if sense_diversity <= 2
            else "medium" if sense_diversity == 3 or len(weak_senses) >= 2
            else "low"
        ),
    }
