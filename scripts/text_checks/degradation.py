# -*- coding: utf-8 -*-
"""degradation.py — 六维 deslop 量化打分与五维退化检测。"""

import re

from .paragraphs import (
    _split_body_paragraphs,
    count_chars,
    formula_dialogue_tags,
    is_title_line,
    narration_len,
    strip_dialogue,
)
from .rules import DIALOGUE_TAG_RE, EMOTION_WORDS, QUOTE_RE, TOXIC_PATTERNS
from .scanners import scan_gate_c, scan_lines, scan_paragraph_tics, scan_structure
from .whitelist import find_non_whitelisted_spans


def deslop_score(text, words, whitelist):
    """v3.0 --deslop 模式：六级量化打分，输出轻/中/重分级建议。

    六级指标（每级 0-100，总分=加权平均）：
      1. 禁用词密度：禁用词命中数 / 千字
      2. 连续排比段数：连续出现否定排比/反序对比的段数
      3. 心理词占比：心理告知句式命中数 / 总句数
      4. 对话标签密度：公式化对话标签（沉声道/淡淡地说…）数 / 千字；普通「说」不计
      5. 平均段落句数：单段句数偏离理想区间（3-6句）
      6. 重复描写密度：复读句与微动作复读命中数 / 千字

    返回 (总分明细字典, 分级, 建议)。
    """
    non_ws, _ = count_chars(text)
    kilo = max(non_ws / 1000.0, 0.001)
    lines = text.splitlines()
    narration = strip_dialogue(text)

    # 1. 禁用词密度（叙述域，尊重整句/成语白名单）
    banned_count = 0
    for line in lines:
        ln = strip_dialogue(line)
        for w in words:
            if w in ln:
                banned_count += len(find_non_whitelisted_spans(w, ln, whitelist))
    banned_density = banned_count / kilo
    score_banned = min(100.0, banned_density * 25.0)

    # 2. 连续排比段数
    paras = _split_body_paragraphs(text)
    para_flags = []
    for p in paras:
        pn = strip_dialogue(p)
        if any(pat.search(pn) for pat, _, _ in TOXIC_PATTERNS[:4]):
            para_flags.append(1)
        else:
            para_flags.append(0)
    # 计算最长连续排比段
    max_run = 0
    run = 0
    for f in para_flags:
        if f:
            run += 1
            max_run = max(max_run, run)
        else:
            run = 0
    score_parallel = min(100.0, max_run * 30.0)

    # 3. 心理词占比
    gate_c_hits = scan_gate_c(lines)
    sents = [s for s in re.split(r"[。！？!?…]+", text) if s.strip()]
    total_sents = max(len(sents), 1)
    psych_ratio = len(gate_c_hits) / total_sents
    score_psych = min(100.0, psych_ratio * 500.0)

    # 4. 对话标签密度
    tag_count = len(formula_dialogue_tags(text))
    tag_density = tag_count / kilo
    score_tag = min(100.0, tag_density * 20.0)

    # 5. 平均段落句数（偏离 1.5-4.5 句理想区间；兼容竖屏网文短段，避免把 2 句段误判成过短）
    para_sent_counts = []
    for p in paras:
        pn = strip_dialogue(p)
        ps = [s for s in re.split(r"[。！？!?…]+", pn) if s.strip()]
        para_sent_counts.append(len(ps))
    if para_sent_counts:
        avg_para_sent = sum(para_sent_counts) / len(para_sent_counts)
        if avg_para_sent < 1.2:
            score_sent = min(100.0, (1.5 - avg_para_sent) * 60.0)
        elif avg_para_sent > 4.5:
            score_sent = min(100.0, (avg_para_sent - 4.5) * 25.0)
        elif avg_para_sent < 1.5:
            score_sent = max(0.0, (1.5 - avg_para_sent) * 20.0)
        else:
            score_sent = max(0.0, 12.0 - abs(avg_para_sent - 3.0) * 8.0)
    else:
        avg_para_sent = 0
        score_sent = 50.0

    # 6. 重复描写密度
    structure_hits = scan_structure(text)
    para_tics = scan_paragraph_tics(text)
    repeat_count = len(structure_hits) + len(para_tics)
    repeat_density = repeat_count / kilo
    score_repeat = min(100.0, repeat_density * 30.0)

    # 加权总分
    total = (score_banned * 0.25 + score_parallel * 0.15 + score_psych * 0.20
             + score_tag * 0.10 + score_sent * 0.15 + score_repeat * 0.15)

    if total < 30:
        level = "轻度"
        advice = "文风整体健康，保持现状。重点关注标记偏高的维度即可。"
    elif total < 60:
        level = "中度"
        advice = "存在明显 AI 腔倾向，建议针对偏高维度做一轮脱水改写。"
    else:
        level = "重度"
        advice = "AI 腔严重，强烈建议整章重写：删排比、拆长段、心理外化、对话标签多样化。"

    detail = {
        "banned_density": round(score_banned, 1),
        "parallel_streak": round(score_parallel, 1),
        "psych_ratio": round(score_psych, 1),
        "tag_density": round(score_tag, 1),
        "para_sent_dev": round(score_sent, 1),
        "repeat_density": round(score_repeat, 1),
        "total": round(total, 1),
        "level": level,
        "raw": {
            "banned_count": banned_count,
            "banned_per_kilo": round(banned_density, 2),
            "max_parallel_run": max_run,
            "psych_hits": len(gate_c_hits),
            "psych_ratio": round(psych_ratio, 4),
            "tag_count": tag_count,
            "tag_per_kilo": round(tag_density, 2),
            "avg_para_sent": round(avg_para_sent, 2),
            "repeat_count": repeat_count,
        },
    }
    return detail, level, advice



def scan_degradation(text, words, whitelist):
    """v3.1 多维退化检测：从五个维度综合判断文本是否在退化。

    返回 [(rule_id, 标签, 证据说明)]。每个维度独立检测，可同时触发多个。
    比原有「禁用词 >3 次」退化检测更全面，覆盖句式/段落/情绪/动词四个新维度。
    """
    hits = []
    narration = strip_dialogue(text)
    non_ws_n = narration_len(text)
    lines = text.splitlines()

    # ① 禁用词退化：同一禁用词 >3 次（叙述域，尊重白名单短语）
    for w in words:
        cnt = sum(
            len(find_non_whitelisted_spans(w, strip_dialogue(line), whitelist))
            for line in lines
            if w in line
        )
        if cnt > 3:
            hits.append(("degradation-banned", f"禁用词退化：「{w}」出现 {cnt} 次",
                         f"同一禁用词 >3 次（叙述域），疑似 AI 反复使用同一词"))

    # ② 句式退化：同一句首模式（前6字）≥4 句连排
    sents_in_narration = [s.strip() for s in re.split(r"[。！？!?…]+", narration) if s.strip()]
    if len(sents_in_narration) >= 4:
        prefixes = [s[:6] for s in sents_in_narration if len(s) >= 4]
        max_run = 0
        current_prefix = ""
        current_run = 0
        worst_prefix = ""
        for pfx in prefixes:
            if pfx == current_prefix:
                current_run += 1
                if current_run > max_run:
                    max_run = current_run
                    worst_prefix = current_prefix
            else:
                current_prefix = pfx
                current_run = 1
        if max_run >= 4:
            preview = worst_prefix if len(worst_prefix) <= 10 else worst_prefix[:10] + "..."
            hits.append(("degradation-syntax", f"句式退化：「{preview}」开头连排 {max_run} 句",
                         f"同一句首模式 ≥4 句连排，句式单调退化"))

    # ③ 段落退化：连续 ≥3 段长度差 ≤5 字（AI 排比段落典型特征）
    # 豁免竖屏健康区（24–42 字）内含对白的短节奏推进段，避免误伤自然对话交锋。
    paras = _split_body_paragraphs(text)
    if len(paras) >= 3:
        raw_para_lens = [len(re.sub(r"\s", "", p)) for p in paras]
        para_lens = [len(re.sub(r"\s", "", strip_dialogue(p))) for p in paras]
        has_dialogue = [bool(QUOTE_RE.search(p)) for p in paras]
        runs = []
        run_start = 0
        for i in range(1, len(para_lens)):
            if abs(para_lens[i] - para_lens[i - 1]) > 5:
                runs.append((run_start, i - 1))
                run_start = i
        runs.append((run_start, len(para_lens) - 1))
        max_nonexempt_run = 0
        for rs, re_idx in runs:
            run_len = re_idx - rs + 1
            if run_len < 3:
                continue
            span_raw_lens = raw_para_lens[rs:re_idx + 1]
            span_has_dialogue = any(has_dialogue[rs:re_idx + 1])
            healthy_dialogue_run = (
                span_has_dialogue
                and run_len < 5
                and all(24 <= l <= 42 for l in span_raw_lens)
            )
            if not healthy_dialogue_run and run_len > max_nonexempt_run:
                max_nonexempt_run = run_len
        if max_nonexempt_run >= 3:
            hits.append(("degradation-paragraph", f"段落退化：连续 {max_nonexempt_run} 段长度差 ≤5 字",
                         f"AI 生成的排比段落长度过于均匀（连续 ≥3 段差 ≤5 字）"))

    # ④ 情绪词退化：同一情绪词在全章出现 ≥4 次
    emotion_counts = {}
    for w in EMOTION_WORDS:
        cnt = text.count(w)
        if cnt >= 4:
            emotion_counts[w] = cnt
    if emotion_counts:
        worst_emotion = max(emotion_counts, key=emotion_counts.get)
        worst_count = emotion_counts[worst_emotion]
        hits.append(("degradation-emotion", f"情绪词退化：「{worst_emotion}」出现 {worst_count} 次",
                     f"同一情绪词 ≥4 次（共 {len(emotion_counts)} 个情绪词超限），情绪泛化失焦"))

    # ⑤ 动词退化：同一动作动词在全章出现 ≥8 次
    action_counts = {}
    for verb in ["转身", "回头", "抬头", "低头", "看向", "看着", "盯着",
                 "走到", "坐下", "站起", "推开门", "走出", "深吸", "闭眼"]:
        cnt = narration.count(verb)
        if cnt >= 8:
            action_counts[verb] = cnt
    if action_counts:
        worst_verb = max(action_counts, key=action_counts.get)
        worst_v_count = action_counts[worst_verb]
        hits.append(("degradation-verb", f"动词退化：「{worst_verb}」出现 {worst_v_count} 次",
                     f"同一动作动词 ≥8 次（共 {len(action_counts)} 个动词超限），动作复读指纹"))

    return hits
