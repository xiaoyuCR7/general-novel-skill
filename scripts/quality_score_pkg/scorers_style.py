"""Dimensions 1-3: AI control, rhythm, and style consistency."""

import re
from pathlib import Path
from typing import Any, Dict, Optional

from .constants import AI_HIGH_FREQ_WORDS, AI_TOXIC_PATTERNS, ENGINEERING_WORDS
from .utils import clamp_score, count_chars, extract_dialogue, read_text, split_paragraphs, split_sentences

def score_ai_control(text: str) -> Dict[str, Any]:
    """维度1：AI腔控制评分。"""
    non_ws, cjk = count_chars(text)
    if cjk == 0:
        return {"score": 0, "details": {"error": "无汉字"}, "issues": ["无汉字内容"]}

    # 叙述/对话分离
    dialogue = extract_dialogue(text)
    narration = text
    for q in re.findall(r'[""\u201c\u201d「」『』][^""\u201c\u201d「」『』]+[""\u201c\u201d「」『』]', text):
        narration = narration.replace(q, "")

    # 1. 禁用词密度
    ai_word_hits = []
    for word in AI_HIGH_FREQ_WORDS:
        count = narration.count(word)
        if count > 0:
            ai_word_hits.append({"word": word, "count": count})
    total_ai_words = sum(h["count"] for h in ai_word_hits)
    ai_word_density = total_ai_words / (cjk / 1000) if cjk > 0 else 0

    # 2. 毒句式
    toxic_hits = []
    for pattern, name in AI_TOXIC_PATTERNS:
        matches = re.findall(pattern, narration)
        if matches:
            toxic_hits.append({"pattern": name, "count": len(matches)})
    total_toxic = sum(h["count"] for h in toxic_hits)

    # 3. 工程词泄漏
    eng_hits = []
    for word in ENGINEERING_WORDS:
        count = text.count(word)
        if count > 0:
            eng_hits.append({"word": word, "count": count})
    total_eng = sum(h["count"] for h in eng_hits)

    # 4. 排比检测（连续3+相似结构）
    para_list = split_paragraphs(narration)
    parallelism_count = 0
    for para in para_list:
        sentences = split_sentences(para)
        if len(sentences) >= 3:
            for i in range(len(sentences) - 2):
                s1, s2, s3 = sentences[i], sentences[i + 1], sentences[i + 2]
                if len(s1) > 5 and len(s2) > 5 and len(s3) > 5:
                    if abs(len(s1) - len(s2)) <= 3 and abs(len(s2) - len(s3)) <= 3:
                        parallelism_count += 1

    # 5. 心理告知密度
    psych_markers = ["他想", "她想", "他觉得", "她觉得", "他感到", "她感到",
                     "心中暗想", "内心深处", "他意识到", "她意识到"]
    psych_count = sum(narration.count(m) for m in psych_markers)
    psych_density = psych_count / (cjk / 1000) if cjk > 0 else 0

    # 6. 对话标签密度
    tag_words = ["说道", "问道", "答道", "喊道", "笑道", "怒道", "冷道",
                 "低声道", "大声道", "轻声道"]
    tag_count = sum(text.count(t) for t in tag_words)
    dialogue_sentences = len(re.findall(r'[""\u201c\u201d「」『』][^""\u201c\u201d「」『』]+[""\u201c\u201d「」『』]', text))
    tag_density = tag_count / dialogue_sentences if dialogue_sentences > 0 else 0

    # 7. 结尾升华检测
    last_para = para_list[-1] if para_list else ""
    summary_markers = ["这一", "注定", "从此", "就这样", "一切", "终于明白",
                       "真正重要的是", "这意味着"]
    has_summary_ending = any(m in last_para for m in summary_markers)

    # 评分计算（扣分制，从100开始）
    score = 100.0
    issues = []

    # 禁用词：每千字1个扣3分
    ded = ai_word_density * 3
    score -= ded
    if ai_word_density > 3:
        issues.append(f"禁用词密度过高: {ai_word_density:.1f}/千字")

    # 毒句式：每个扣5分
    score -= total_toxic * 5
    if total_toxic > 0:
        issues.append(f"毒句式命中 {total_toxic} 处")

    # 工程词：每个扣8分
    score -= total_eng * 8
    if total_eng > 0:
        issues.append(f"工程词泄漏 {total_eng} 处")

    # 排比：每组扣4分
    score -= parallelism_count * 4
    if parallelism_count > 2:
        issues.append(f"连续排比 {parallelism_count} 组")

    # 心理告知：每千字1个扣2分
    score -= psych_density * 2

    # 对话标签过密：>0.8扣分
    if tag_density > 0.8:
        score -= (tag_density - 0.8) * 30
        issues.append(f"对话标签过密: {tag_density:.2f}")

    # 结尾升华
    if has_summary_ending:
        score -= 10
        issues.append("结尾升华/总结")

    score = clamp_score(score)

    return {
        "score": round(score, 1),
        "details": {
            "ai_word_density": round(ai_word_density, 2),
            "ai_word_hits": ai_word_hits[:5],
            "toxic_hits": toxic_hits,
            "engineering_leaks": eng_hits,
            "parallelism_count": parallelism_count,
            "psych_density": round(psych_density, 2),
            "tag_density": round(tag_density, 2),
            "summary_ending": has_summary_ending,
        },
        "issues": issues,
    }


# =========================================================
# 维度2：节奏控制评分
# =========================================================

def score_rhythm(text: str, book_dir: Optional[Path] = None,
                 chapter: Optional[int] = None) -> Dict[str, Any]:
    """维度2：节奏控制评分。"""
    non_ws, cjk = count_chars(text)
    paras = split_paragraphs(text)
    sentences = split_sentences(text)

    if not sentences:
        return {"score": 0, "details": {"error": "无有效句子"}, "issues": ["无有效句子"]}

    # 1. 段落长度分布
    para_lengths = [count_chars(p)[0] for p in paras]
    avg_para = sum(para_lengths) / len(para_lengths) if para_lengths else 0

    # 段落长度方差（检测是否过于均匀）
    if len(para_lengths) > 1:
        variance = sum((l - avg_para) ** 2 for l in para_lengths) / len(para_lengths)
        std_dev = variance ** 0.5
    else:
        std_dev = 0

    # 2. 句长分布
    sent_lengths = [count_chars(s)[0] for s in sentences]
    avg_sent = sum(sent_lengths) / len(sent_lengths) if sent_lengths else 0

    # 长短句交替
    short_sents = sum(1 for l in sent_lengths if 0 < l < 10)
    long_sents = sum(1 for l in sent_lengths if l > 20)
    alternation_ratio = short_sents / long_sents if long_sents > 0 else short_sents

    # 3. 对话/叙述比
    dialogue = extract_dialogue(text)
    dialogue_chars = count_chars(dialogue)[0]
    dialogue_ratio = dialogue_chars / non_ws if non_ws > 0 else 0

    # 4. 场景转换密度
    transition_markers = ["随后", "接着", "与此同时", "不久", "紧接着",
                          "这时", "就在", "正当", "忽然", "突然", "这时"]
    transition_count = sum(text.count(t) for t in transition_markers)
    transition_density = transition_count / (cjk / 1000) if cjk > 0 else 0

    # 5. 检查节奏配额文件（如果有）
    quota_penalty = 0
    quota_issues = []
    if book_dir and chapter:
        quota_file = book_dir / "追踪" / "节奏配额.md"
        if quota_file.exists():
            quota_text = read_text(quota_file)
            if quota_text:
                # 简单检查：本章是否有配额声明
                ch_pattern = rf"\|\s*{chapter}\s*\|"
                if re.search(ch_pattern, quota_text):
                    # 检查是否有连续快档
                    recent_chs = []
                    for m in re.finditer(r"\|\s*(\d+)\s*\|\s*(快|慢|中)", quota_text):
                        ch_num = int(m.group(1))
                        gear = m.group(2)
                        if ch_num <= chapter and ch_num >= chapter - 3:
                            recent_chs.append((ch_num, gear))
                    recent_chs.sort()
                    if len(recent_chs) >= 2:
                        fast_count = sum(1 for _, g in recent_chs if g == "快")
                        if fast_count >= 2 and recent_chs[-1][1] == "快":
                            quota_penalty = 15
                            quota_issues.append("连续快档")

    # 评分
    score = 100.0
    issues = []

    # 段落过于均匀（std_dev 太小）
    if 0 < avg_para < 500 and std_dev < avg_para * 0.3:
        score -= 10
        issues.append("段落长度过于均匀")

    # 句长过于均匀
    if sent_lengths and len(sent_lengths) > 5:
        sent_std = (sum((l - avg_sent) ** 2 for l in sent_lengths) / len(sent_lengths)) ** 0.5
        if sent_std < avg_sent * 0.3:
            score -= 8
            issues.append("句长过于均匀")

    # 长短句交替不足
    if alternation_ratio < 0.3 and long_sents > 5:
        score -= 10
        issues.append("长短句交替不足")

    # 对话占比异常
    if dialogue_ratio < 0.1 and cjk > 1000:
        score -= 8
        issues.append("对话占比过低")
    elif dialogue_ratio > 0.7:
        score -= 5
        issues.append("对话占比过高")

    # 场景转换过密或过疏
    if transition_density > 5:
        score -= 5
        issues.append("场景转换过密")
    elif transition_density < 0.5 and cjk > 2000:
        score -= 5
        issues.append("场景转换过疏")

    # 配额违规
    score -= quota_penalty
    issues.extend(quota_issues)

    score = clamp_score(score)

    return {
        "score": round(score, 1),
        "details": {
            "avg_para_length": round(avg_para, 1),
            "para_std_dev": round(std_dev, 1),
            "avg_sent_length": round(avg_sent, 1),
            "alternation_ratio": round(alternation_ratio, 2),
            "dialogue_ratio": round(dialogue_ratio, 2),
            "transition_density": round(transition_density, 2),
            "quota_penalty": quota_penalty,
        },
        "issues": issues,
    }


# =========================================================
# 维度3：文风一致性评分
# =========================================================

def score_style_consistency(text: str, book_dir: Optional[Path] = None) -> Dict[str, Any]:
    """维度3：文风一致性评分。"""
    non_ws, cjk = count_chars(text)
    sentences = split_sentences(text)
    paras = split_paragraphs(text)

    if not sentences or cjk == 0:
        return {"score": 0, "details": {"error": "文本不足"}, "issues": ["文本不足"]}

    # 计算当前章节的六维文风指标
    avg_sent = sum(count_chars(s)[0] for s in sentences) / len(sentences)

    dialogue = extract_dialogue(text)
    dialogue_chars = count_chars(dialogue)[0]
    dialogue_ratio = dialogue_chars / non_ws if non_ws > 0 else 0

    para_lengths = [count_chars(p)[0] for p in paras]
    para_lengths_sorted = sorted(para_lengths)
    median_para = para_lengths_sorted[len(para_lengths_sorted) // 2] if para_lengths_sorted else 0

    # 标点节奏
    punct_end = len(re.findall(r"[。！？!?]", text))
    punct_special = len(re.findall(r"[？…]", text))
    punct_rhythm = punct_special / punct_end if punct_end > 0 else 0

    # 句式偏好
    short_sents = sum(1 for l in [count_chars(s)[0] for s in sentences] if 0 < l < 10)
    long_sents = sum(1 for l in [count_chars(s)[0] for s in sentences] if l > 20)
    style_pref = short_sents / long_sents if long_sents > 0 else float(short_sents)

    current_metrics = {
        "avg_sent": avg_sent,
        "dialogue_ratio": dialogue_ratio * 100,
        "median_para": median_para,
        "punct_rhythm": punct_rhythm * 100,
        "style_pref": style_pref,
    }

    # 尝试加载文风锚
    anchor_metrics = None
    deviations = []
    if book_dir:
        anchor_file = book_dir / "设定" / "文风锚.md"
        if not anchor_file.exists():
            anchor_file = book_dir / "设定" / "文风指纹.md"
        if anchor_file.exists():
            anchor_text = read_text(anchor_file)
            if anchor_text:
                anchor_metrics = parse_style_anchor(anchor_text)

    if anchor_metrics:
        tolerances = [3, 5, 10, 2, 0.2]
        keys = ["avg_sent", "dialogue_ratio", "median_para", "punct_rhythm", "style_pref"]
        for i, key in enumerate(keys):
            tol = tolerances[i]
            cur = current_metrics.get(key, 0)
            anc = anchor_metrics.get(key, cur)
            diff = abs(cur - anc)
            if diff > tol:
                deviations.append({
                    "dimension": key,
                    "current": round(cur, 2),
                    "anchor": round(anc, 2),
                    "diff": round(diff, 2),
                    "tolerance": tol,
                })

    # 评分
    score = 100.0
    issues = []

    if deviations:
        # 每个偏离维度扣10分
        score -= len(deviations) * 10
        for d in deviations:
            issues.append(f"文风偏离: {d['dimension']} 偏差 {d['diff']}")

    if not anchor_metrics:
        # 没有文风锚，给中性分（不奖不罚）
        score = 75.0
        issues.append("未找到文风锚文件，按中性分评估")

    score = clamp_score(score)

    return {
        "score": round(score, 1),
        "details": {
            "current_metrics": {k: round(v, 2) for k, v in current_metrics.items()},
            "anchor_found": anchor_metrics is not None,
            "deviations": deviations,
        },
        "issues": issues,
    }


def parse_style_anchor(text: str) -> Optional[Dict[str, float]]:
    """从文风锚 Markdown 解析六维指标。"""
    metrics = {}
    patterns = {
        "avg_sent": r"平均句长[：:]\s*([\d.]+)",
        "dialogue_ratio": r"对话占比[：:]\s*([\d.]+)",
        "median_para": r"段落中位长度[：:]\s*([\d.]+)",
        "punct_rhythm": r"标点节奏[：:]\s*([\d.]+)",
        "style_pref": r"句式偏好[：:]\s*([\d.]+)",
    }
    for key, pattern in patterns.items():
        m = re.search(pattern, text)
        if m:
            try:
                metrics[key] = float(m.group(1))
            except ValueError:
                pass
    return metrics if metrics else None
