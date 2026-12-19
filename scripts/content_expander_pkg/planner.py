# -*- coding: utf-8 -*-
"""planner.py — 综合分析、扩充建议报告与分步扩充方案生成。"""

from typing import Any, Dict, Optional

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
    EXPANSION_EFFICIENCY,
    STRATEGY_NAMES,
    VERSION,
)
from .priority import (
    calculate_priorities,
    infer_chapter_type,
    recommend_strategy_combo,
)
from .suggestions import (
    generate_concrete_suggestions,
)
from .text_utils import (
    count_chars,
    count_chinese_chars,
    split_paragraphs,
)

def analyze_text(text: str, target_chars: int = 3000, chapter_type: Optional[str] = None) -> Dict[str, Any]:
    """全面分析文本，输出扩充建议（v2.0 增强版）。"""
    paragraphs = split_paragraphs(text)
    total_chars = count_chars(text)
    chinese_chars = count_chinese_chars(text)
    gap = max(0, target_chars - total_chars)

    # 八种策略分析
    scene_analysis = analyze_scene_depth(paragraphs)
    dialogue_analysis = analyze_dialogue_quality(text, paragraphs)
    psych_analysis = analyze_psychological_depth(paragraphs)
    action_analysis = analyze_action_detail(paragraphs)
    transition_analysis = analyze_transitions(paragraphs)
    worldbuilding_analysis = analyze_worldbuilding(paragraphs)
    foreshadowing_analysis = analyze_foreshadowing(paragraphs)
    synesthesia_analysis = analyze_synesthesia(paragraphs)

    # 章节类型推断
    inferred_type, type_scores = infer_chapter_type(text, paragraphs)
    final_type = chapter_type if chapter_type else inferred_type

    # 优先级计算
    priorities = calculate_priorities(text, paragraphs, target_chars, final_type)

    # 策略组合推荐
    combo = recommend_strategy_combo(priorities)

    # 主策略具体建议
    primary_suggestions = []
    if combo["primary"]:
        primary_suggestions = generate_concrete_suggestions(
            combo["primary"]["code"], paragraphs, text, num_suggestions=4
        )

    # 辅助策略具体建议
    secondary_suggestions = []
    for sec in combo["secondary"]:
        sec_sugs = generate_concrete_suggestions(sec["code"], paragraphs, text, num_suggestions=2)
        secondary_suggestions.extend(sec_sugs)

    # 估算增字（基于建议条数 * 效率）
    total_estimate = 0
    for s in primary_suggestions + secondary_suggestions:
        total_estimate += EXPANSION_EFFICIENCY.get(s["strategy"], 100)

    return {
        "version": VERSION,
        "file": "",
        "total_chars": total_chars,
        "chinese_chars": chinese_chars,
        "target_chars": target_chars,
        "char_gap": gap,
        "paragraph_count": len(paragraphs),
        "needs_expansion": gap > 100,
        "chapter_type": final_type,
        "chapter_type_inferred": inferred_type,
        "chapter_type_scores": type_scores,
        "priorities": [
            {"code": code, "name": STRATEGY_NAMES.get(code, code), "weight": weight, "reason": reason}
            for code, weight, reason in priorities
        ],
        "strategy_combo": combo,
        "primary_suggestions": primary_suggestions,
        "secondary_suggestions": secondary_suggestions,
        "estimated_expansion_total": total_estimate,
        "details": {
            "scene": scene_analysis,
            "dialogue": dialogue_analysis,
            "psychological": psych_analysis,
            "action": action_analysis,
            "transition": transition_analysis,
            "worldbuilding": worldbuilding_analysis,
            "foreshadowing": foreshadowing_analysis,
            "synesthesia": synesthesia_analysis,
        },
    }


def generate_suggestions(analysis: Dict[str, Any]) -> str:
    """生成人类可读的扩充建议报告（v2.0 增强版）。"""
    lines = []
    lines.append("# 内容扩充建议报告")
    lines.append(f"\n生成引擎：content_expander.py v{VERSION}")
    lines.append(f"\n## 基本信息")
    lines.append(f"- 当前字数：{analysis['total_chars']}（汉字 {analysis['chinese_chars']}）")
    lines.append(f"- 目标字数：{analysis['target_chars']}")
    lines.append(f"- 字数缺口：{analysis['char_gap']}")
    lines.append(f"- 段落数：{analysis['paragraph_count']}")
    lines.append(f"- 章节类型：{analysis['chapter_type']}（自动推断：{analysis['chapter_type_inferred']}）")

    if not analysis["needs_expansion"]:
        lines.append("\n✅ 字数达标，无需扩充。")
        return "\n".join(lines)

    # 优先级排序
    lines.append(f"\n## 扩充策略优先级排序（8种）")
    for i, s in enumerate(analysis["priorities"], 1):
        lines.append(f"{i}. **{s['name']}** ({s['code']}) — 权重: {s['weight']} | 理由: {s['reason']}")

    # 推荐组合
    combo = analysis["strategy_combo"]
    lines.append(f"\n## 推荐策略组合（1主+2辅）")
    if combo["primary"]:
        p = combo["primary"]
        lines.append(f"- **主策略**：{p['name']}（权重 {p['weight']}）— {p['reason']}")
    for j, s in enumerate(combo["secondary"], 1):
        lines.append(f"- **辅助策略{j}**：{s['name']}（权重 {s['weight']}）— {s['reason']}")
    lines.append(f"- **预估增字量**：约 {combo['estimated_expansion_chars']} 字")
    lines.append(f"- **组合评分**：{combo['combo_score']}")

    # 具体建议 - 主策略
    lines.append(f"\n## 主策略具体建议（{combo['primary']['name'] if combo['primary'] else '无'}）")
    for i, sug in enumerate(analysis["primary_suggestions"], 1):
        lines.append(f"\n### 建议 {i}：{sug['direction']}")
        lines.append(f"- **位置**：第 {sug['paragraph_index']+1} 段（{sug['location']}）")
        lines.append(f"- **扩写方向**：{sug['example']}")

    # 具体建议 - 辅助策略
    if analysis["secondary_suggestions"]:
        lines.append(f"\n## 辅助策略具体建议")
        current_strategy = None
        idx_count = 0
        for sug in analysis["secondary_suggestions"]:
            sname = STRATEGY_NAMES.get(sug["strategy"], sug["strategy"])
            if sname != current_strategy:
                current_strategy = sname
                idx_count = 0
                lines.append(f"\n### 【{sname}】")
            idx_count += 1
            lines.append(f"\n**建议 {idx_count}**：{sug['direction']}")
            lines.append(f"- 位置：第 {sug['paragraph_index']+1} 段（{sug['location']}）")
            lines.append(f"- 扩写方向：{sug['example']}")

    # 各维度详细分析
    lines.append("\n## 各维度详细分析")
    details = analysis["details"]

    # 1. 场景
    scene = details["scene"]
    lines.append(f"\n### 1. 场景扩充 (scene_expansion)")
    lines.append(f"- 含场景描写的段落：{scene['scene_paragraph_count']}/{scene['total_paragraphs']} ({scene['scene_ratio']:.1%})")
    lines.append(f"- 扩充潜力：{scene['expansion_potential']}")
    if scene["needs_expansion"]:
        lines.append("- ⚠️ 场景描写不足")

    # 2. 对话
    dialogue = details["dialogue"]
    lines.append(f"\n### 2. 对话丰富 (dialogue_enrichment)")
    lines.append(f"- 对话占比：{dialogue['dialogue_ratio']:.1%}")
    lines.append(f"- 对话数量：{dialogue['dialogue_count']}（短{dialogue['short_dialogues']}/中{dialogue['medium_dialogues']}/长{dialogue['long_dialogues']}）")
    lines.append(f"- 带动作垫底的对话：{dialogue['dialogues_with_action']}")
    lines.append(f"- 扩充潜力：{dialogue['expansion_potential']}")
    if dialogue["needs_enrichment"]:
        lines.append("- ⚠️ 对话占比偏低")

    # 3. 心理
    psych = details["psychological"]
    lines.append(f"\n### 3. 心理深度 (psychological_depth)")
    lines.append(f"- 含心理描写的段落：{psych['psych_paragraph_count']}/{psych['total_paragraphs']} ({psych['psych_ratio']:.1%})")
    lines.append(f"- 直接告知情绪词：{psych['direct_emotion_count']} 处")
    lines.append(f"- 扩充潜力：{psych['expansion_potential']}")
    if psych["needs_deepening"]:
        lines.append("- ⚠️ 心理描写不足或过度直白")

    # 4. 动作
    action = details["action"]
    lines.append(f"\n### 4. 动作细节 (action_detail)")
    lines.append(f"- 动作密集段：{action['action_paragraph_count']}")
    lines.append(f"- 过短动作段：{action['short_action_paragraphs']}")
    lines.append(f"- 扩充潜力：{action['expansion_potential']}")
    if action["needs_detailing"]:
        lines.append("- ⚠️ 动作描写过短")

    # 5. 过渡
    transition = details["transition"]
    lines.append(f"\n### 5. 过渡润滑 (transition_smoothing)")
    lines.append(f"- 突兀过渡：{transition['abrupt_transition_count']} 处")
    lines.append(f"- 扩充潜力：{transition['expansion_potential']}")
    if transition["needs_smoothing"]:
        lines.append(f"- ⚠️ 过渡突兀位置：{transition['abrupt_positions']}")

    # 6. 世界观
    wb = details["worldbuilding"]
    lines.append(f"\n### 6. 世界观植入 (worldbuilding)")
    lines.append(f"- 含设定信息的段落：{wb['worldbuilding_paragraph_count']}/{wb['total_paragraphs']} ({wb['worldbuilding_ratio']:.1%})")
    lines.append(f"- 设定关键词提及：{wb['worldbuilding_mentions']} 次")
    lines.append(f"- 可植入段落：{wb['implantable_count']} 处")
    lines.append(f"- 扩充潜力：{wb['expansion_potential']}")
    if wb["needs_embedding"]:
        lines.append("- ⚠️ 世界观信息偏少，有植入空间")

    # 7. 伏笔
    fs = details["foreshadowing"]
    lines.append(f"\n### 7. 伏笔埋设 (foreshadowing)")
    lines.append(f"- 含伏笔/悬念词的段落：{fs['foreshadowing_paragraph_count']}/{fs['total_paragraphs']} ({fs['foreshadowing_ratio']:.1%})")
    lines.append(f"- 伏笔词提及：{fs['foreshadowing_mentions']} 次")
    lines.append(f"- 可埋设位置：{fs['slot_count']} 处")
    lines.append(f"- 扩充潜力：{fs['expansion_potential']}")
    if fs["needs_foreshadowing"]:
        lines.append("- ⚠️ 伏笔密度偏低")

    # 8. 感官通感
    syn = details["synesthesia"]
    lines.append(f"\n### 8. 感官通感 (synesthesia)")
    sense_names = {"visual": "视觉", "auditory": "听觉", "olfactory": "嗅觉", "gustatory": "味觉", "tactile": "触觉"}
    lines.append(f"- 感官丰富度：{syn['sense_diversity']}/5 种")
    lines.append(f"- 活跃感官：{'、'.join(sense_names.get(s, s) for s in syn['active_senses'])}")
    lines.append(f"- 薄弱感官：{'、'.join(sense_names.get(s, s) for s in syn['weak_senses']) if syn['weak_senses'] else '无'}")
    lines.append(f"- 单感官段落：{len(syn['single_sense_paragraphs'])} 处")
    lines.append(f"- 扩充潜力：{syn['expansion_potential']}")
    if syn["needs_enrichment"]:
        lines.append("- ⚠️ 感官描写不够丰富")

    lines.append("\n## 扩充纪律")
    lines.append("- 扩充不是注水：每句新增内容必须服务于情绪/人设/剧情/信息四职之一")
    lines.append("- 扩充有上限：单章扩充不超过原字数的30%，超过应考虑拆章")
    lines.append("- 扩充后必须重跑 check_text.py 确认无新增AI腔")
    lines.append("- 扩充后必须重跑 rhythm_guard.py 确认节奏配额无越界")

    return "\n".join(lines)


def generate_expansion_plan(analysis: Dict[str, Any]) -> str:
    """生成完整扩充方案（精简版，聚焦行动项）。"""
    lines = []
    lines.append("# 完整扩充方案")
    lines.append(f"\n引擎版本：v{VERSION}")
    lines.append(f"\n## 概览")
    lines.append(f"- 当前字数：{analysis['total_chars']} / 目标：{analysis['target_chars']}")
    lines.append(f"- 字数缺口：{analysis['char_gap']} 字")
    lines.append(f"- 章节类型：{analysis['chapter_type']}")
    lines.append(f"- 预估可扩充：约 {analysis['estimated_expansion_total']} 字")

    combo = analysis["strategy_combo"]
    lines.append(f"\n## 策略组合")
    if combo["primary"]:
        lines.append(f"- 主策略：**{combo['primary']['name']}**（{combo['primary']['code']}）")
    for j, s in enumerate(combo["secondary"], 1):
        lines.append(f"- 辅助{j}：{s['name']}（{s['code']}）")

    lines.append(f"\n## 行动清单")

    all_suggestions = analysis["primary_suggestions"] + analysis["secondary_suggestions"]
    for i, sug in enumerate(all_suggestions, 1):
        sname = STRATEGY_NAMES.get(sug["strategy"], sug["strategy"])
        lines.append(f"\n### [{i}] {sname} — {sug['direction']}")
        lines.append(f"- 位置：第 {sug['paragraph_index']+1} 段（{sug['location']}）")
        lines.append(f"- 操作：{sug['example']}")
        lines.append(f"- 预估增字：约 {EXPANSION_EFFICIENCY.get(sug['strategy'], 100)} 字")

    lines.append(f"\n## 注意事项")
    lines.append("- 优先执行主策略建议，再酌情执行辅助策略")
    lines.append("- 扩充过程中注意节奏平衡，不要让某一维度过度膨胀")
    lines.append("- 扩充后请重新运行 analyze 验证效果")

    return "\n".join(lines)
