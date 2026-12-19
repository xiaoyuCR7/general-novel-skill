# -*- coding: utf-8 -*-
"""suggestions.py — 段落级具体化扩充建议生成器。"""

from typing import Any, Dict, List

import re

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
from .constants import (
    QUOTE_PATTERN,
)
from .text_utils import (
    count_chars,
)

def generate_concrete_suggestions(
    strategy_code: str,
    paragraphs: List[str],
    text: str,
    num_suggestions: int = 4,
) -> List[Dict[str, Any]]:
    """为指定策略生成具体可执行的写作建议。

    每条建议包含：位置（开头/中间/结尾/特定段落）、扩写方向、示例。
    """
    suggestions = []

    if strategy_code == "scene_expansion":
        analysis = analyze_scene_depth(paragraphs)
        # 找缺少场景描写的段落位置
        sparse_positions = []
        for i, p in enumerate(paragraphs):
            if i not in analysis["scene_paragraph_indices"] and count_chars(p) >= 30:
                sparse_positions.append(i)
                if len(sparse_positions) >= num_suggestions:
                    break

        templates = [
            ("角色初到新地点时，用2-3句环境描写建立空间感",
             "用视线引导法：从远到近或从上到下，依次交代空间边界、关键物件、氛围色调"),
            ("情绪转折前，用环境细节做情绪铺垫",
             "将角色内心状态投射到环境上：压抑时天色阴沉，释然时微风拂面"),
            ("战斗/冲突场景补充空间感",
             "交代地形特征、障碍物分布、双方距离，让动作有空间参照"),
            ("角色独处时用环境反衬心境",
             "空房间的回声、钟表滴答、窗外雨声，用环境声放大孤独或紧张感"),
        ]
        for idx in range(min(num_suggestions, len(templates))):
            pos_idx = sparse_positions[idx] if idx < len(sparse_positions) else min(idx, len(paragraphs)-1)
            location = _describe_location(pos_idx, len(paragraphs))
            direction, example = templates[idx]
            suggestions.append({
                "strategy": strategy_code,
                "location": location,
                "paragraph_index": pos_idx,
                "direction": direction,
                "example": example,
            })

    elif strategy_code == "dialogue_enrichment":
        analysis = analyze_dialogue_quality(text, paragraphs)
        # 找对话段和叙事段的位置
        dialogue_paras = [i for i, p in enumerate(paragraphs) if re.search(QUOTE_PATTERN, p)]
        narrative_paras = [i for i, p in enumerate(paragraphs)
                          if not re.search(QUOTE_PATTERN, p) and count_chars(p) >= 40]

        templates = [
            ("把信息密集的叙述改为对话交付",
             "让角色在互动中自然带出设定/背景，而非作者旁白式说明"),
            ("给短句对话加微动作垫底",
             "在台词前后插入手部动作、眼神变化、身体微移，展示人物态度"),
            ("在角色互动中补充日常型对话",
             "增加1-2轮寒暄/调侃/斗嘴，展示人物关系和性格反差"),
            ("加入潜台词：话里有话",
             "让角色说的话和真实意图有偏差，用语气/停顿/动作暗示真实想法"),
        ]
        for idx in range(min(num_suggestions, len(templates))):
            if idx < len(dialogue_paras):
                pos_idx = dialogue_paras[idx]
            elif narrative_paras:
                pos_idx = narrative_paras[idx % len(narrative_paras)]
            else:
                pos_idx = min(idx, len(paragraphs)-1)
            location = _describe_location(pos_idx, len(paragraphs))
            direction, example = templates[idx]
            suggestions.append({
                "strategy": strategy_code,
                "location": location,
                "paragraph_index": pos_idx,
                "direction": direction,
                "example": example,
            })

    elif strategy_code == "psychological_depth":
        analysis = analyze_psychological_depth(paragraphs)
        # 优先在直接情绪词的位置建议
        target_positions = list(analysis.get("direct_emotion_positions", []))
        if len(target_positions) < num_suggestions:
            # 补充关键段落
            for i in range(len(paragraphs)):
                if i not in target_positions and count_chars(paragraphs[i]) >= 30:
                    target_positions.append(i)
                    if len(target_positions) >= num_suggestions:
                        break

        templates = [
            ("用身体细节替代直接情绪词",
             "把「他很紧张」改为「他的手指碰到门把手又缩回来，碰了三次才握住」"),
            ("关键决策前补内心权衡过程",
             "不是总结性的「他决定去」，而是选择与放弃的挣扎、利弊的瞬间掂量"),
            ("情绪转折点的内心独白碎片",
             "用碎片化的思绪、闪回的画面、未说出口的话，展示情绪的烈度"),
            ("角色对自身情绪的觉察与反思",
             "让角色意识到自己的反常，追问「我为什么会这样」，增加人物深度"),
        ]
        for idx in range(min(num_suggestions, len(templates))):
            pos_idx = target_positions[idx] if idx < len(target_positions) else min(idx, len(paragraphs)-1)
            location = _describe_location(pos_idx, len(paragraphs))
            direction, example = templates[idx]
            suggestions.append({
                "strategy": strategy_code,
                "location": location,
                "paragraph_index": pos_idx,
                "direction": direction,
                "example": example,
            })

    elif strategy_code == "action_detail":
        analysis = analyze_action_detail(paragraphs)
        target_positions = list(analysis.get("action_paragraph_indices", []))
        if not target_positions:
            target_positions = [i for i in range(min(num_suggestions, len(paragraphs)))]

        templates = [
            ("拆解关键动作的全过程",
             "不是「他出拳打飞了对方」，是「拳头擦着风声过去，对方格挡的手臂弯了一个不该弯的角度」"),
            ("补充动作的身体后果",
             "打完后的手麻、肩酸、喘息、踉跄，让动作有代价感"),
            ("利用环境道具增强动作画面感",
             "武器划破空气的啸声、脚步踩碎瓦片的脆响、墙体被撞击后的裂痕"),
            ("动作间的节奏变化",
             "快-慢-快的节奏交替：暴风骤雨的连击后，一个定格的慢动作特写"),
        ]
        for idx in range(min(num_suggestions, len(templates))):
            pos_idx = target_positions[idx % len(target_positions)] if target_positions else min(idx, len(paragraphs)-1)
            location = _describe_location(pos_idx, len(paragraphs))
            direction, example = templates[idx]
            suggestions.append({
                "strategy": strategy_code,
                "location": location,
                "paragraph_index": pos_idx,
                "direction": direction,
                "example": example,
            })

    elif strategy_code == "transition_smoothing":
        analysis = analyze_transitions(paragraphs)
        target_positions = list(analysis.get("abrupt_positions", []))
        # 如果没有突兀过渡，也建议在场景切换处优化
        if len(target_positions) < num_suggestions:
            for i in range(1, len(paragraphs)):
                if i not in target_positions:
                    target_positions.append(i)
                    if len(target_positions) >= num_suggestions:
                        break

        templates = [
            ("用角色的位移过渡场景",
             "不要「忽然到了XX」，而是「穿过三道门，转过回廊尽头，才看到那扇紧闭的铁门」"),
            ("用时间流逝的感知过渡",
             "通过光影变化、身体疲劳、事件进度来暗示时间推移，而非「三天后」"),
            ("用感官切换过渡视角",
             "上一段在看，下一段从听开始：「脚步声从走廊尽头传来时，他正盯着墙上的画」"),
            ("用角色思绪串联场景",
             "让角色在上一个场景的思考延续到下一个场景，用内心线索串联空间切换"),
        ]
        for idx in range(min(num_suggestions, len(templates))):
            pos_idx = target_positions[idx] if idx < len(target_positions) else min(idx+1, len(paragraphs)-1)
            location = _describe_location(pos_idx, len(paragraphs))
            direction, example = templates[idx]
            suggestions.append({
                "strategy": strategy_code,
                "location": location,
                "paragraph_index": pos_idx,
                "direction": direction,
                "example": example,
            })

    elif strategy_code == "worldbuilding":
        analysis = analyze_worldbuilding(paragraphs)
        target_positions = list(analysis.get("implantable_paragraph_indices", []))
        if len(target_positions) < num_suggestions:
            for i in range(len(paragraphs)):
                if i not in target_positions:
                    target_positions.append(i)
                    if len(target_positions) >= num_suggestions:
                        break

        templates = [
            ("通过角色视角自然带出势力格局",
             "让角色在行走/观察中注意到某势力的标记、服饰、建筑风格，顺带交代势力关系"),
            ("用道具/建筑展示世界规则",
             "角色触碰某件物品时，自然解释其运行原理、等级体系、稀有程度"),
            ("通过传闻/闲话植入历史背景",
             "让路人对话或告示牌信息带出历史事件、上古传说、地域渊源"),
            ("在行动中展示修炼/能力体系",
             "角色使用能力时，交代境界划分、功法层级、资源消耗等设定细节"),
        ]
        for idx in range(min(num_suggestions, len(templates))):
            pos_idx = target_positions[idx] if idx < len(target_positions) else min(idx, len(paragraphs)-1)
            location = _describe_location(pos_idx, len(paragraphs))
            direction, example = templates[idx]
            suggestions.append({
                "strategy": strategy_code,
                "location": location,
                "paragraph_index": pos_idx,
                "direction": direction,
                "example": example,
            })

    elif strategy_code == "foreshadowing":
        analysis = analyze_foreshadowing(paragraphs)
        slots = analysis.get("foreshadowing_slots", [])

        templates = [
            ("章节开头：植入环境异常感",
             "用一个不合常理的细节开场：「今天的雾气特别浓，连三步外的灯笼都看不清」"),
            ("中间过渡：角色的莫名不安",
             "在情节推进中插入一瞬的违和感：「他忽然觉得有人在看自己，回头却什么都没有」"),
            ("章节结尾：留下悬念钩子",
             "结尾处揭示一个反常信息：「他没注意到，墙角那盆枯萎的花，花瓣上凝着一滴血」"),
            ("人物对话中藏暗线",
             "让某个角色说一句当时看似无关紧要、事后回想另有深意的话"),
        ]
        for idx in range(min(num_suggestions, len(templates))):
            if idx < len(slots):
                pos_idx = slots[idx]["paragraph_index"]
            else:
                pos_idx = min(idx, len(paragraphs)-1)
            location = _describe_location(pos_idx, len(paragraphs))
            direction, example = templates[idx]
            suggestions.append({
                "strategy": strategy_code,
                "location": location,
                "paragraph_index": pos_idx,
                "direction": direction,
                "example": example,
            })

    elif strategy_code == "synesthesia":
        analysis = analyze_synesthesia(paragraphs)
        weak_senses = analysis.get("weak_senses", [])
        single_sense_paras = analysis.get("single_sense_paragraphs", [])

        sense_names = {
            "visual": "视觉", "auditory": "听觉", "olfactory": "嗅觉",
            "gustatory": "味觉", "tactile": "触觉",
        }

        templates = [
            ("为薄弱感官补充描写",
             f"当前{'、'.join(sense_names.get(s, s) for s in weak_senses) if weak_senses else '部分感官'}描写不足，可在关键场景补充"),
            ("单感官段落扩充为多感官",
             "只有视觉的场景加入声音和气味：「画面之外，还能闻到焦糊味，听见噼啪的燃烧声」"),
            ("用通感修辞强化情绪",
             "跨感官比喻：「她的声音冷得像冰」「那颜色尖厉得刺耳」，用感官错位增强冲击力"),
            ("情绪高潮处的感官轰炸",
             "在关键情节节点同时调动多感官：视觉冲击+听觉轰鸣+触觉震颤，形成沉浸式体验"),
        ]
        target_positions = single_sense_paras[:num_suggestions] if single_sense_paras else list(range(min(num_suggestions, len(paragraphs))))
        for idx in range(min(num_suggestions, len(templates))):
            pos_idx = target_positions[idx] if idx < len(target_positions) else min(idx, len(paragraphs)-1)
            location = _describe_location(pos_idx, len(paragraphs))
            direction, example = templates[idx]
            suggestions.append({
                "strategy": strategy_code,
                "location": location,
                "paragraph_index": pos_idx,
                "direction": direction,
                "example": example,
            })

    return suggestions


def _describe_location(paragraph_index: int, total_paragraphs: int) -> str:
    """描述段落在章节中的位置。"""
    if total_paragraphs <= 0:
        return "未知位置"
    ratio = paragraph_index / total_paragraphs
    if ratio < 0.15:
        return "开头"
    elif ratio < 0.35:
        return "前中段"
    elif ratio < 0.65:
        return "中间"
    elif ratio < 0.85:
        return "后中段"
    else:
        return "结尾"
