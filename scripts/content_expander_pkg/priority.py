# -*- coding: utf-8 -*-
"""priority.py — 章节类型推断、策略优先级引擎与冲突检测/组合推荐。"""

from typing import Any, Dict, List, Optional, Tuple

from .constants import (
    BASE_PRIORITY_BY_TYPE,
    EXPANSION_EFFICIENCY,
    STRATEGY_CONFLICTS,
    STRATEGY_NAMES,
)
from .analyzers import (
    analyze_action_detail,
    analyze_dialogue_quality,
    analyze_foreshadowing,
    analyze_psychological_depth,
    analyze_scene_depth,
    analyze_synesthesia,
    analyze_transitions,
    analyze_worldbuilding,
)
from .text_utils import (
    calculate_dialogue_ratio,
    count_chars,
    keyword_density,
)
from .constants import (
    ACTION_KEYWORDS,
    FORESHADOWING_KEYWORDS,
    PSYCH_KEYWORDS,
    TRANSITION_MARKERS,
    WORLDBUILDING_KEYWORDS,
)

def infer_chapter_type(text: str, paragraphs: List[str]) -> Tuple[str, Dict[str, float]]:
    """根据关键词密度自动推断章节类型。

    返回 (类型代码, 各类型置信度字典)
    """
    scores = {}

    # 战斗型：动作词密度高
    action_density = keyword_density(text, ACTION_KEYWORDS)
    scores["battle"] = action_density * 100  # 放大到可读范围

    # 情感型：心理词+对话占比
    psych_density = keyword_density(text, PSYCH_KEYWORDS)
    dialogue_ratio = calculate_dialogue_ratio(text)
    scores["emotional"] = (psych_density * 80 + dialogue_ratio * 0.5)

    # 过渡型：过渡标记多，动作少
    transition_density = keyword_density(text, TRANSITION_MARKERS)
    scores["transition"] = transition_density * 150 + (1.0 / (action_density * 100 + 1)) * 0.1

    # 悬疑型：伏笔词密度高
    foreshadow_density = keyword_density(text, FORESHADOWING_KEYWORDS)
    scores["suspense"] = foreshadow_density * 120

    # 世界观型：设定词密度高
    wb_density = keyword_density(text, WORLDBUILDING_KEYWORDS)
    scores["worldbuilding"] = wb_density * 80

    # 归一化处理，找出最高分
    max_score = max(scores.values()) if scores else 0
    if max_score < 0.001:
        # 所有分数极低，默认为过渡型
        return "transition", scores

    # 找出最高分类型
    best_type = max(scores, key=scores.get)
    return best_type, scores


# =========================================================
# 优先级分析引擎
# =========================================================

def calculate_priorities(
    text: str,
    paragraphs: List[str],
    target_chars: int,
    chapter_type: Optional[str] = None,
) -> List[Tuple[str, float, str]]:
    """计算各扩充策略的优先级权重。

    输入：章节文本、段落列表、目标字数、章节类型（可选，自动推断）
    输出：策略优先级列表 [(strategy_code, weight, reason), ...]，按权重降序排列
    """
    total_chars = count_chars(text)
    gap = max(0, target_chars - total_chars)

    # 自动推断章节类型（如果未提供）
    if chapter_type is None:
        chapter_type, _ = infer_chapter_type(text, paragraphs)

    # 获取八种策略的分析结果
    scene_a = analyze_scene_depth(paragraphs)
    dialogue_a = analyze_dialogue_quality(text, paragraphs)
    psych_a = analyze_psychological_depth(paragraphs)
    action_a = analyze_action_detail(paragraphs)
    transition_a = analyze_transitions(paragraphs)
    worldbuilding_a = analyze_worldbuilding(paragraphs)
    foreshadowing_a = analyze_foreshadowing(paragraphs)
    synesthesia_a = analyze_synesthesia(paragraphs)

    analyses = {
        "scene_expansion": scene_a,
        "dialogue_enrichment": dialogue_a,
        "psychological_depth": psych_a,
        "action_detail": action_a,
        "transition_smoothing": transition_a,
        "worldbuilding": worldbuilding_a,
        "foreshadowing": foreshadowing_a,
        "synesthesia": synesthesia_a,
    }

    # 获取该章节类型下的基础优先级
    base_priorities = BASE_PRIORITY_BY_TYPE.get(chapter_type, {})

    # 计算综合权重
    potential_multiplier = {"high": 3.0, "medium": 2.0, "low": 1.0}
    results = []

    for strategy_code in STRATEGY_NAMES:
        analysis = analyses[strategy_code]
        potential = analysis.get("expansion_potential", "low")
        base = base_priorities.get(strategy_code, 1)
        mult = potential_multiplier.get(potential, 1.0)

        # 字数缺口越大，高潜力策略的权重越高
        gap_factor = 1.0
        if gap > 500:
            gap_factor = 1.0 + (gap / 2000)  # 缺口越大，放大系数越高

        weight = round(base * mult * gap_factor, 2)

        # 生成理由
        reasons = []
        reasons.append(f"章节类型[{chapter_type}]基础权重{base}")
        reasons.append(f"扩充潜力[{potential}]")
        if gap > 0:
            reasons.append(f"字数缺口{gap}字")

        reason_str = "；".join(reasons)
        results.append((strategy_code, weight, reason_str))

    # 按权重降序排列
    results.sort(key=lambda x: x[1], reverse=True)
    return results


def check_conflict(strategy_a: str, strategy_b: str) -> bool:
    """检测两个策略是否存在冲突（不能同时为主策略）。"""
    conflicts_a = STRATEGY_CONFLICTS.get(strategy_a, set())
    conflicts_b = STRATEGY_CONFLICTS.get(strategy_b, set())
    return strategy_b in conflicts_a or strategy_a in conflicts_b


def recommend_strategy_combo(
    priorities: List[Tuple[str, float, str]],
) -> Dict[str, Any]:
    """推荐主策略 + 辅助策略组合（1主+2辅）。

    算法：
    1. 优先级最高的为候选主策略
    2. 从剩余策略中选出与主策略不冲突、且权重最高的2个作为辅助
    3. 返回组合及预估增字量
    """
    if not priorities:
        return {
            "primary": None,
            "secondary": [],
            "estimated_expansion": 0,
            "combo_score": 0,
        }

    # 主策略：优先级最高
    primary_code, primary_weight, primary_reason = priorities[0]

    # 辅助策略：从剩余中选与主策略不冲突的前2个
    secondary = []
    for code, weight, reason in priorities[1:]:
        if len(secondary) >= 2:
            break
        if not check_conflict(primary_code, code):
            # 检查辅助策略之间是否冲突
            conflict_with_existing = any(check_conflict(code, s[0]) for s in secondary)
            if not conflict_with_existing:
                secondary.append((code, weight, reason))

    # 如果辅助策略不足2个，放宽条件（允许辅助间轻度冲突）
    if len(secondary) < 2:
        for code, weight, reason in priorities[1:]:
            if len(secondary) >= 2:
                break
            if code == primary_code:
                continue
            if any(s[0] == code for s in secondary):
                continue
            if not check_conflict(primary_code, code):
                secondary.append((code, weight, reason))

    # 如果还不够，再放宽（即使与主策略有冲突，也可以作为辅助）
    if len(secondary) < 2:
        for code, weight, reason in priorities[1:]:
            if len(secondary) >= 2:
                break
            if code == primary_code:
                continue
            if any(s[0] == code for s in secondary):
                continue
            secondary.append((code, weight, reason))

    # 估算组合增字量
    est_primary = EXPANSION_EFFICIENCY.get(primary_code, 100) * 4  # 主策略约4条建议
    est_secondary = sum(EXPANSION_EFFICIENCY.get(s[0], 100) * 2 for s in secondary)  # 各2条
    estimated_expansion = est_primary + est_secondary

    # 组合评分（主策略权重 + 辅助权重的一半）
    combo_score = round(primary_weight + sum(s[1] * 0.5 for s in secondary), 2)

    return {
        "primary": {
            "code": primary_code,
            "name": STRATEGY_NAMES.get(primary_code, primary_code),
            "weight": primary_weight,
            "reason": primary_reason,
        },
        "secondary": [
            {
                "code": code,
                "name": STRATEGY_NAMES.get(code, code),
                "weight": weight,
                "reason": reason,
            }
            for code, weight, reason in secondary
        ],
        "estimated_expansion_chars": estimated_expansion,
        "combo_score": combo_score,
    }
