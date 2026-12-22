"""Dimensions 4-7: emotion/action stats, structure/hook density, dialogue, readability."""

import re
from typing import Any, Dict

from .constants import EMOTION_LIMITATIONS, OPENING_CONFLICT_RE, OPENING_HOOK_WINDOW, SCORE_SCOPE
from .utils import clamp_score, count_chars, extract_dialogue, split_paragraphs, split_sentences

def score_emotional_impact(text: str) -> Dict[str, Any]:
    """维度4：情绪词与动作词统计；保留旧数值，不判断情感效果。"""
    non_ws, cjk = count_chars(text)
    paras = split_paragraphs(text)

    if cjk < 100:
        return {"score": 0, "details": {"error": "文本过短"}, "issues": ["文本过短"],
                "score_scope": SCORE_SCOPE, "limitations": EMOTION_LIMITATIONS}

    # 1. 情绪词密度
    positive_words = ["兴奋", "激动", "开心", "喜悦", "振奋", "骄傲", "满足",
                      "温暖", "感动", "幸福", "畅快", "爽", "得意", "欣慰"]
    negative_words = ["愤怒", "悲伤", "恐惧", "绝望", "痛苦", "焦虑", "不安",
                      "紧张", "心痛", "心碎", "悲哀", "恐惧", "惆怅", "孤独"]
    intense_words = ["崩溃", "爆发", "怒吼", "咆哮", "撕心", "震怒", "狂喜",
                     "疯狂", "癫狂", "绝望"]

    pos_count = sum(text.count(w) for w in positive_words)
    neg_count = sum(text.count(w) for w in negative_words)
    intense_count = sum(text.count(w) for w in intense_words)
    total_emotion = pos_count + neg_count + intense_count
    emotion_density = total_emotion / (cjk / 1000) if cjk > 0 else 0

    # 2. 情绪转折检测
    emotion_transitions = 0
    for i in range(len(paras) - 1):
        para1 = paras[i]
        para2 = paras[i + 1]
        para1_pos = sum(para1.count(w) for w in positive_words)
        para1_neg = sum(para1.count(w) for w in negative_words)
        para2_pos = sum(para2.count(w) for w in positive_words)
        para2_neg = sum(para2.count(w) for w in negative_words)
        if (para1_neg > para1_pos and para2_pos > para2_neg) or \
           (para1_pos > para1_neg and para2_neg > para2_pos):
            emotion_transitions += 1

    # 3. 动作冲突密度
    action_verbs = ["冲", "打", "踢", "挥", "斩", "刺", "劈", "挡", "抓",
                    "推", "拉", "撞", "摔", "跃", "扑"]
    action_count = sum(text.count(v) for v in action_verbs)
    action_density = action_count / (cjk / 1000) if cjk > 0 else 0

    # 4. 感叹号密度
    excl_count = text.count("！") + text.count("!")
    excl_density = excl_count / (cjk / 1000) if cjk > 0 else 0

    # 5. 身体反应描写（替代情绪词）
    body_words = ["手抖", "颤抖", "心跳", "呼吸", "瞳孔", "拳头", "咬牙",
                  "攥紧", "掌心", "额头", "脊背", "喉结"]
    body_count = sum(text.count(w) for w in body_words)

    # 评分
    score = 60.0  # 基础分
    issues = []

    # 情绪密度
    if emotion_density > 3:
        score += 15
    elif emotion_density > 1.5:
        score += 10
    elif emotion_density > 0.5:
        score += 5
    else:
        score -= 10
        issues.append(f"情绪词命中密度: {emotion_density:.2f}/千字（统计低值，需结合场景意图复核）")

    # 情绪转折
    if emotion_transitions >= 2:
        score += 10
    elif emotion_transitions >= 1:
        score += 5
    else:
        score -= 5

    # 动作冲突
    if action_density > 5:
        score += 10
    elif action_density > 2:
        score += 5
    elif action_density < 0.5:
        score -= 5
        issues.append(f"动作词表命中密度: {action_density:.2f}/千字（统计低值，不代表缺少有效动作描写）")

    # 感叹号（适度加分，过多扣分）
    if 1 <= excl_density <= 3:
        score += 5
    elif excl_density > 5:
        score -= 5
        issues.append(f"感叹号密度: {excl_density:.2f}/千字（统计高值，需结合场景意图复核）")

    # 身体词表命中（仅保留旧计分规则，不判断展示效果）
    if body_count >= 3:
        score += 8
    elif body_count >= 1:
        score += 4

    score = clamp_score(score)

    return {
        "score": round(score, 1),
        "details": {
            "emotion_density": round(emotion_density, 2),
            "positive_count": pos_count,
            "negative_count": neg_count,
            "intense_count": intense_count,
            "emotion_transitions": emotion_transitions,
            "action_density": round(action_density, 2),
            "excl_density": round(excl_density, 2),
            "body_reaction_count": body_count,
        },
        "score_scope": SCORE_SCOPE,
        "limitations": EMOTION_LIMITATIONS,
        "issues": issues,
    }


def check_opening_hook_density(text: str, window: int = OPENING_HOOK_WINDOW) -> Dict[str, Any]:
    """检测开篇前 300 字（非空白正文）的冲突/反常信号密度。"""
    paras = split_paragraphs(text)
    body = "".join(paras) if paras else text
    compact = re.sub(r"\s+", "", body)
    sample = compact[:window]
    sample_len = len(sample)
    hits = OPENING_CONFLICT_RE.findall(sample)
    density = (len(hits) / sample_len * 100.0) if sample_len > 0 else 0.0
    low_density = sample_len >= 120 and len(hits) == 0
    return {
        "window_chars": sample_len,
        "conflict_hits": len(hits),
        "conflict_density_per_100": round(density, 2),
        "sample_terms": hits[:6],
        "low_density": low_density,
    }


def score_structure(text: str) -> Dict[str, Any]:
    """维度5：结构完整性评分（承接→发展→结算→钩子四段式）。"""
    non_ws, cjk = count_chars(text)
    paras = split_paragraphs(text)

    if len(paras) < 4:
        return {"score": 50, "details": {"para_count": len(paras)}, "issues": ["段落过少，无法判定结构"]}

    # 将段落分为四段
    total_paras = len(paras)
    q1 = total_paras // 4
    q2 = total_paras // 2
    q3 = total_paras * 3 // 4

    sections = {
        "承接": paras[:q1] if q1 > 0 else paras[:1],
        "发展": paras[q1:q2] if q2 > q1 else paras[1:2],
        "结算": paras[q2:q3] if q3 > q2 else paras[2:3],
        "钩子": paras[q3:] if q3 < total_paras else paras[-1:],
    }

    # 1. 承接段：是否回顾上章/建立场景
    opening_text = "\n".join(sections["承接"])
    has_context = bool(re.search(r"[上昨前回]|此时|此刻|这边|那边", opening_text))
    has_scene = bool(re.search(r"天色|环境|四周|空气|光线|声音|远处|近处", opening_text))

    # 2. 发展段：是否有冲突/推进
    develop_text = "\n".join(sections["发展"])
    has_conflict = bool(re.search(r"但|然而|却|不料|突然|危机|危险|敌人|对手", develop_text))
    has_progress = bool(re.search(r"于是|因此|所以|决定|选择|开始|终于", develop_text))

    # 3. 结算段：是否有结果/收益
    settle_text = "\n".join(sections["结算"])
    has_result = bool(re.search(r"成功|失败|获得|失去|赢了|输了|结果|最终|终于", settle_text))

    # 4. 钩子段：是否有悬念/预告
    hook_text = "\n".join(sections["钩子"])
    has_suspense = bool(re.search(r"[?？]|不知道|究竟|到底|何时|如何|谁|什么", hook_text))
    has_cliffhanger = bool(re.search(r"突然|忽然|就在这时|却见|不料|此时", hook_text))
    has预告 = bool(re.search(r"明天|接下来|以后|未来|即将|将会|下一步", hook_text))

    # 开篇前 300 字冲突/反常密度
    opening_hook = check_opening_hook_density(text)

    # 评分
    score = 100.0
    issues = []

    if opening_hook["low_density"]:
        issues.append("前300字缺少冲突/反常信号（建议按「反常事件 + 即时损失/悬念 + 具象道具落点」切入）")

    if not has_context and not has_scene:
        score -= 10
        issues.append("承接段缺少上章回顾或场景建立")
    if not has_conflict and not has_progress:
        score -= 15
        issues.append("发展段缺少冲突或推进")
    if not has_result:
        score -= 15
        issues.append("结算段缺少明确结果")
    if not has_suspense and not has_cliffhanger and not has预告:
        score -= 20
        issues.append("钩子段缺少悬念/断章")

    # 段落比例检查
    section_lengths = {k: sum(count_chars(p)[0] for p in v) for k, v in sections.items()}
    total_len = sum(section_lengths.values())
    if total_len > 0:
        ratios = {k: v / total_len for k, v in section_lengths.items()}
        # 承接过长
        if ratios.get("承接", 0) > 0.35:
            score -= 8
            issues.append("承接段占比过高")
        # 钩子过短
        if ratios.get("钩子", 0) < 0.05:
            score -= 8
            issues.append("钩子段占比过低")
        # 发展段应是最长
        if ratios.get("发展", 0) < ratios.get("承接", 0):
            score -= 5
            issues.append("发展段短于承接段")

    score = clamp_score(score)

    return {
        "score": round(score, 1),
        "details": {
            "section_lengths": {k: v for k, v in section_lengths.items()},
            "has_context": has_context,
            "has_scene": has_scene,
            "has_conflict": has_conflict,
            "has_progress": has_progress,
            "has_result": has_result,
            "has_suspense": has_suspense,
            "has_cliffhanger": has_cliffhanger,
            "opening_conflict_hits": opening_hook["conflict_hits"],
            "opening_conflict_density_per_100": opening_hook["conflict_density_per_100"],
        },
        "issues": issues,
    }


# =========================================================
# 维度6：对话质量评分
# =========================================================

def score_dialogue(text: str) -> Dict[str, Any]:
    """维度6：对话质量评分。"""
    non_ws, cjk = count_chars(text)

    # 提取对话
    dialogue_matches = re.findall(r'([""\u201c\u201d「」『』])([^""\u201c\u201d「」『』]+)\1', text)
    if not dialogue_matches:
        return {"score": 70, "details": {"dialogue_count": 0}, "issues": ["无对话"]}

    dialogues = [m[1] for m in dialogue_matches]
    dialogue_text = "\n".join(dialogues)
    dialogue_chars = count_chars(dialogue_text)[0]
    dialogue_ratio = dialogue_chars / non_ws if non_ws > 0 else 0

    # 1. 对话标签密度
    tag_words = ["说道", "问道", "答道", "喊道", "笑道", "怒道", "冷道",
                 "低声道", "大声道", "轻声道", "道"]
    tag_count = sum(text.count(t) for t in tag_words)
    tag_density = tag_count / len(dialogues) if dialogues else 0

    # 2. 无标签对话占比（好现象）
    no_tag_count = 0
    for d in dialogues:
        # 检查对话前后是否有标签
        idx = text.find(d)
        if idx >= 0:
            context = text[max(0, idx - 5):idx + len(d) + 10]
            if not any(t in context for t in tag_words):
                no_tag_count += 1
    no_tag_ratio = no_tag_count / len(dialogues) if dialogues else 0

    # 3. 对话长度分布
    dial_lengths = [count_chars(d)[0] for d in dialogues]
    avg_dial = sum(dial_lengths) / len(dial_lengths) if dial_lengths else 0

    # 4. 口语化指标
    colloquial_words = ["嗯", "啊", "哦", "呃", "嘿", "哈", "嘛", "吧", "呢",
                        "呀", "喂", "嗨", "唉", "切", "滚", "靠"]
    colloquial_count = sum(dialogue_text.count(w) for w in colloquial_words)
    colloquial_density = colloquial_count / len(dialogues) if dialogues else 0

    # 5. 冲突对话检测
    conflict_words = ["你", "凭什么", "为什么", "不行", "不可能", "不要", "不能",
                      "必须", "一定", "绝不", "休想"]
    conflict_count = sum(dialogue_text.count(w) for w in conflict_words)
    has_conflict = conflict_count > len(dialogues) * 0.3

    # 6. 对话多样性（不同长度）
    if len(dial_lengths) > 1:
        dial_std = (sum((l - avg_dial) ** 2 for l in dial_lengths) / len(dial_lengths)) ** 0.5
        dial_diversity = dial_std / avg_dial if avg_dial > 0 else 0
    else:
        dial_diversity = 0

    # 评分
    score = 100.0
    issues = []

    # 对话占比
    if dialogue_ratio < 0.1:
        score -= 15
        issues.append("对话占比过低")
    elif dialogue_ratio > 0.6:
        score -= 5

    # 标签密度
    if tag_density > 0.7:
        score -= 15
        issues.append(f"对话标签过密: {tag_density:.2f}")
    elif tag_density > 0.5:
        score -= 8

    # 无标签占比（好现象）
    if no_tag_ratio > 0.5:
        score += 5
    elif no_tag_ratio < 0.2:
        score -= 5
        issues.append("几乎每句对话都有标签")

    # 口语化
    if colloquial_density > 0.5:
        score += 5
    elif colloquial_density < 0.1:
        score -= 8
        issues.append("对话缺乏口语化")

    # 冲突
    if has_conflict:
        score += 5
    else:
        score -= 3

    # 多样性
    if dial_diversity < 0.3 and len(dialogues) > 3:
        score -= 8
        issues.append("对话长度过于均匀")

    score = clamp_score(score)

    return {
        "score": round(score, 1),
        "details": {
            "dialogue_count": len(dialogues),
            "dialogue_ratio": round(dialogue_ratio, 2),
            "tag_density": round(tag_density, 2),
            "no_tag_ratio": round(no_tag_ratio, 2),
            "avg_dialogue_length": round(avg_dial, 1),
            "colloquial_density": round(colloquial_density, 2),
            "has_conflict": has_conflict,
            "diversity": round(dial_diversity, 2),
        },
        "issues": issues,
    }


# =========================================================
# 维度7：可读性评分
# =========================================================

def score_readability(text: str) -> Dict[str, Any]:
    """维度7：可读性评分。"""
    non_ws, cjk = count_chars(text)
    paras = split_paragraphs(text)
    sentences = split_sentences(text)

    if not sentences or cjk == 0:
        return {"score": 0, "details": {"error": "文本不足"}, "issues": ["文本不足"]}

    # 1. 平均段落长度
    para_lengths = [count_chars(p)[0] for p in paras]
    avg_para = sum(para_lengths) / len(para_lengths) if para_lengths else 0

    # 2. 长段落占比
    long_paras = sum(1 for l in para_lengths if l > 200)
    long_para_ratio = long_paras / len(paras) if paras else 0

    # 3. 句长分布
    sent_lengths = [count_chars(s)[0] for s in sentences]
    avg_sent = sum(sent_lengths) / len(sent_lengths) if sent_lengths else 0
    long_sents = sum(1 for l in sent_lengths if l > 40)
    long_sent_ratio = long_sents / len(sent_lengths) if sent_lengths else 0

    # 4. 过渡词密度
    transition_words = ["但是", "然而", "不过", "因此", "所以", "于是", "接着",
                        "随后", "然后", "这时", "此刻", "与此同时", "不久"]
    transition_count = sum(text.count(w) for w in transition_words)
    transition_density = transition_count / (cjk / 1000) if cjk > 0 else 0

    # 5. 信息密度（实词占比的近似）
    function_words = ["的", "了", "是", "在", "有", "和", "就", "不", "都",
                      "一", "上", "也", "很", "到", "说", "要", "去", "会",
                      "着", "看", "想", "这", "那", "他", "她"]
    func_count = sum(text.count(w) for w in function_words)
    func_ratio = func_count / (cjk / 10) if cjk > 0 else 0

    # 6. 空行/换行节奏
    line_count = len([l for l in text.split("\n") if l.strip()])
    short_line_ratio = sum(1 for l in text.split("\n") if l.strip() and count_chars(l)[0] < 30) / line_count if line_count else 0

    # 评分
    score = 100.0
    issues = []

    # 段落长度
    if avg_para > 150:
        score -= 10
        issues.append(f"平均段落过长: {avg_para:.0f}字")
    elif avg_para < 20:
        score -= 5

    # 长段落占比
    if long_para_ratio > 0.3:
        score -= 10
        issues.append("长段落过多")

    # 句长
    if avg_sent > 25:
        score -= 8
        issues.append(f"平均句长偏长: {avg_sent:.1f}字")
    elif avg_sent < 8:
        score -= 5

    # 长句占比
    if long_sent_ratio > 0.2:
        score -= 8

    # 过渡词
    if transition_density < 1 and cjk > 1000:
        score -= 5
        issues.append("过渡词过少")
    elif transition_density > 5:
        score -= 5

    # 虚词占比（过高=信息密度低）
    if func_ratio > 5:
        score -= 8
        issues.append("虚词占比过高，信息密度低")

    # 短行比（手机端阅读友好）
    if short_line_ratio > 0.5:
        score += 5
    elif short_line_ratio < 0.2 and cjk > 1000:
        score -= 5
        issues.append("短行占比低，手机端阅读不友好")

    score = clamp_score(score)

    return {
        "score": round(score, 1),
        "details": {
            "avg_para_length": round(avg_para, 1),
            "long_para_ratio": round(long_para_ratio, 2),
            "avg_sent_length": round(avg_sent, 1),
            "long_sent_ratio": round(long_sent_ratio, 2),
            "transition_density": round(transition_density, 2),
            "func_ratio": round(func_ratio, 2),
            "short_line_ratio": round(short_line_ratio, 2),
        },
        "issues": issues,
    }
