# -*- coding: utf-8 -*-
"""ai_scanners.py — v3.2 AI 模式整合检测、低连接词密度、段落重复度、跳过密度与退化指纹。"""

import hashlib
import re

from .paragraphs import _split_body_paragraphs, formula_dialogue_tags, strip_dialogue
from .rules import (
    ACTION_LIST_VERBS,
    BANNED_WORDS,
    COINCIDENCE_MIN_HITS,
    COINCIDENCE_PATTERN,
    COINCIDENCE_PER_KILO,
    CONNECTIVE_PATTERN,
    FORMULA_TAG_MIN_HITS,
    FORMULA_TAG_PER_KILO,
    INFO_DUMP_PATTERN,
    LOW_CONNECTIVE_LONG_SENTENCE,
    LOW_CONNECTIVE_MIN_NARRATION,
    LOW_CONNECTIVE_MIN_SENTENCES,
    LOW_CONNECTIVE_SHORT_RUN,
    LOW_CONNECTIVE_SIGNAL_RATIO,
    QUOTE_RE,
    SENT_LEN_MONOTONY_WINDOW,
    STATIC_DESC_ACTION_RATIO,
    STATIC_DESC_MIN_CHARS,
    STATIC_DESC_PATTERN,
    STUTTER_MAX_SENT,
    TRANSITION_TIC_MIN_HITS,
    TRANSITION_TIC_PER_KILO,
    TRANSITION_TIC_WORDS,
)
from .scanners import (
    scan_blocking_patterns,
    scan_density,
    scan_gate_c,
    scan_lines,
    scan_paragraph_tics,
    scan_structure,
    scan_trailer,
)


def scan_low_connective_density(text):
    """Detect outline-like narration while preserving dialogue and short peaks.

    The signal is intentionally advisory and conservative: either a sustained
    seven-sentence staccato run or a substantial narration sample is required,
    and both connective words and sentence groups must be scarce.
    """
    narration = strip_dialogue(text).replace("「」", "").replace('""', "")
    sentences = []
    for raw in re.split(r"[。！？!?…]+", narration):
        sentence = re.sub(r"[\s#>*_`，,、；;：:]", "", raw)
        if sentence:
            sentences.append(sentence)
    if not sentences:
        return None

    short_run = 0
    longest_short_run = 0
    for sentence in sentences:
        if len(sentence) <= STUTTER_MAX_SENT:
            short_run += 1
            longest_short_run = max(longest_short_run, short_run)
        else:
            short_run = 0

    narration_chars = sum(len(sentence) for sentence in sentences)
    enough_sample = (
        longest_short_run >= LOW_CONNECTIVE_SHORT_RUN
        or (
            narration_chars >= LOW_CONNECTIVE_MIN_NARRATION
            and len(sentences) >= LOW_CONNECTIVE_MIN_SENTENCES
        )
    )
    if not enough_sample:
        return None

    connective_count = len(CONNECTIVE_PATTERN.findall(narration))
    long_sentences = sum(
        1 for sentence in sentences if len(sentence) >= LOW_CONNECTIVE_LONG_SENTENCE
    )
    connected_signals = connective_count + long_sentences
    signal_ratio = connected_signals / len(sentences)
    if connective_count >= 2 or signal_ratio >= LOW_CONNECTIVE_SIGNAL_RATIO:
        return None

    evidence = (
        f"叙述 {len(sentences)} 句 / {narration_chars} 字，最长短句连排 "
        f"{longest_short_run} 句，连接信号 {connected_signals} 个；"
        "修复缺失的指代、因果与句群连接，禁止全局填充套词"
    )
    return evidence


def scan_ai_patterns(text, lines=None, words=None, whitelist=None, style_exemptions=None):
    """v3.2 综合AI模式检测：整合20种AI写作模式，返回统一格式命中列表。

    整合已有检测器 + 新增4种模式，输出统一结构：
    [(rule_id, 标签, 证据说明, severity)]

    severity: "blocking" / "advisory"
    """
    if lines is None:
        lines = text.splitlines()
    if words is None:
        words = BANNED_WORDS
    whitelist = whitelist or set()
    non_ws = len(re.sub(r"\s", "", text))
    kilo = max(non_ws / 1000.0, 0.001)

    hits = []

    # === 已有检测器整合 ===

    # 1. 禁用词命中（blocking）
    banned, toxic = scan_lines(lines, words, whitelist, style_exemptions)
    if banned:
        hits.append(("ai-banned-words", f"禁用词命中 {len(banned)} 处",
                     f"命中词: {', '.join(set(b[1] for b in banned[:5]))}",
                     "blocking"))

    # 2. 毒句式（blocking）
    if toxic:
        hits.append(("ai-toxic-syntax", f"毒句式命中 {len(toxic)} 处",
                     f"句式: {', '.join(set(t[2] for t in toxic[:3]))}",
                     "blocking"))

    # 3. 解释腔（blocking）
    gate_g = scan_blocking_patterns(lines, style_exemptions)
    explainer_hits = [h for h in gate_g if h[1] == "explainer-tone"]
    if explainer_hits:
        hits.append(("ai-explainer-tone", f"解释腔命中 {len(explainer_hits)} 处",
                     "上帝视角剧透/解释因果/叙述者定性",
                     "blocking"))
    meta_hits = [h for h in gate_g if h[1] == "meta-leak"]
    if meta_hits:
        hits.append(("ai-meta-leak", f"工程词泄漏 {len(meta_hits)} 处",
                     f"命中: {', '.join(sorted(set(h[3] for h in meta_hits))[:5])}",
                     "blocking"))

    # 4. 拒绝语（blocking）
    refusal_hits = [h for h in gate_g if h[1] == "refusal-tone"]
    if refusal_hits:
        hits.append(("ai-refusal-tone", f"AI助手身份残留 {len(refusal_hits)} 处",
                     "AI拒绝语或身份声明残留", "blocking"))

    # 5. 心理告知（advisory）
    gate_c = scan_gate_c(lines)
    if gate_c:
        hits.append(("ai-psych-telling", f"心理告知命中 {len(gate_c)} 处",
                     "直接陈述情绪而非展示", "advisory"))

    # 6. 预告式收尾（blocking）
    trailer = scan_trailer(text)
    if trailer:
        hits.append(("ai-trailer-ending", f"预告式收尾 {len(trailer)} 处",
                     "「才刚刚开始」类预告句式", "blocking"))

    # 7. 密度型检测（advisory）
    density = scan_density(text, non_ws)
    density_map = {
        "abstract-summary-tic": ("ai-abstract-summary", "抽象总结密度过高"),
        "micro-action-tic": ("ai-micro-action", "微动作复读密度过高"),
        "metaphor-density-tic": ("ai-metaphor-density", "比喻密度过高"),
        "reasoning-chain-tic": ("ai-reasoning-chain", "解释链密度过高"),
        "quote-emphasis-tic": ("ai-quote-emphasis", "引号强调滥用"),
        "bare-contrast-tic": ("ai-bare-contrast", "否定对比成片"),
        "body-cliche-tic": ("ai-body-cliche", "身体反应套词密度过高"),
        "tension-adverb-tic": ("ai-tension-adverb", "高压动作副词套词密度过高"),
        "narrator-gloss-tic": ("ai-narrator-gloss", "叙述者点评密度过高"),
        "one-line-paragraph-tic": ("ai-one-line-paragraph", "一行一段过多"),
    }
    for d in density:
        rule_id = d[0]
        if rule_id in density_map:
            ai_id, label = density_map[rule_id]
            hits.append((ai_id, label, d[2], "advisory"))

    # 8. 结构型检测（advisory）
    struct = scan_structure(text)
    struct_map = {
        "long-paragraph": ("ai-long-paragraph", "长段落"),
        "dense-paragraphs": ("ai-dense-paragraphs", "平均段落偏长"),
        "period-stutter": ("ai-period-stutter", "碎句号电报体"),
        "action-list-tic": ("ai-action-list", "动作清单"),
        "repeat-sentence": ("ai-repeat-sentence", "复读句"),
        "tail-repeat-ending": ("ai-tail-repeat-ending", "末两段疑似重复收尾"),
        "markdown-residue": ("ai-markdown-residue", "正文残留 Markdown 标记"),
        "truncation": ("ai-truncation", "结尾疑似截断"),
    }
    for s in struct:
        rule_id = s[0]
        if rule_id in struct_map:
            ai_id, label = struct_map[rule_id]
            hits.append((ai_id, label, s[2], "advisory"))

    # 9. 段落级检测（advisory）
    para_tics = scan_paragraph_tics(text)
    para_map = {
        "causal-chain-tic": ("ai-causal-chain", "因果链密度过高"),
        "formula-density": ("ai-formula-density", "套词密度过高"),
        "action-sent-list": ("ai-action-list-para", "段落级动作清单"),
    }
    for p in para_tics:
        rule_id = p[0]
        if rule_id in para_map:
            ai_id, label = para_map[rule_id]
            hits.append((ai_id, label, p[2], "advisory"))

    low_connective = scan_low_connective_density(text)
    if low_connective:
        hits.append(("ai-low-connective-density",
                     "叙述连接密度过低（像提纲/电报体）",
                     low_connective,
                     "advisory"))

    # === 新增检测器 ===

    # 10. 过渡词模板化（advisory）
    transition_count = 0
    transition_words_hit = set()
    for line in lines:
        for w in TRANSITION_TIC_WORDS:
            cnt = line.count(w)
            if cnt > 0:
                transition_count += cnt
                transition_words_hit.add(w)
    if transition_count >= TRANSITION_TIC_MIN_HITS or \
       transition_count / kilo >= TRANSITION_TIC_PER_KILO:
        hits.append(("ai-transition-tic",
                     f"过渡词模板化 {transition_count} 处",
                     f"高频过渡词: {', '.join(sorted(transition_words_hit)[:5])}",
                     "advisory"))

    # 11. 信息倾倒（advisory）
    info_dumps = INFO_DUMP_PATTERN.findall(text)
    if info_dumps:
        hits.append(("ai-info-dump",
                     f"信息倾倒 {len(info_dumps)} 处",
                     "大段设定/数值/分类直接灌入正文",
                     "advisory"))

    # 12. 巧合推进（advisory）
    coincidences = COINCIDENCE_PATTERN.findall(text)
    if len(coincidences) >= COINCIDENCE_MIN_HITS or \
       len(coincidences) / kilo >= COINCIDENCE_PER_KILO:
        hits.append(("ai-coincidence",
                     f"巧合推进 {len(coincidences)} 处",
                     "过多使用「恰好/凑巧/偏偏」推进剧情",
                     "advisory"))

    # 13. 句长单调（advisory）
    sents = [len(re.sub(r"\s", "", s)) for s in re.split(r"[。！？!?…]+", text) if s.strip()]
    if len(sents) >= SENT_LEN_MONOTONY_WINDOW:
        # 检查滑动窗口
        for i in range(len(sents) - SENT_LEN_MONOTONY_WINDOW + 1):
            window = sents[i:i + SENT_LEN_MONOTONY_WINDOW]
            if max(window) - min(window) <= 5 and max(window) > 0:
                hits.append(("ai-sent-len-monotony",
                             f"句长单调（连续{SENT_LEN_MONOTONY_WINDOW}句方差极小）",
                             f"句长范围 {min(window)}-{max(window)} 字",
                             "advisory"))
                break

    # 14. 静态描写过多（advisory）
    paras = _split_body_paragraphs(text)
    static_count = 0
    for para in paras:
        para_chars = len(re.sub(r"\s", "", para))
        if para_chars >= STATIC_DESC_MIN_CHARS:
            static_hits = len(STATIC_DESC_PATTERN.findall(para))
            action_hits = len(ACTION_LIST_VERBS.findall(para))
            if static_hits >= 2 and action_hits / max(para_chars / 10, 1) < STATIC_DESC_ACTION_RATIO:
                static_count += 1
    if static_count >= 2:
        hits.append(("ai-static-description",
                     f"静态描写段 {static_count} 处",
                     "无动作推进的纯环境/氛围描写过多",
                     "advisory"))

    # 15. 对话标签单一（advisory）
    # 普通「说」重复不算问题；只看带固定语气修饰的公式化标签是否成片。
    formula_tags = formula_dialogue_tags(text)
    if len(formula_tags) >= FORMULA_TAG_MIN_HITS and \
       len(formula_tags) / kilo >= FORMULA_TAG_PER_KILO:
        hits.append(("ai-tag-monotony",
                     f"对话标签公式化（{len(formula_tags)} 处带固定语气修饰）",
                     f"标签: {', '.join(sorted(set(formula_tags))[:5])}",
                     "advisory"))

    # 16. 段落节奏均一（advisory）
    non_empty_paras = [p for p in paras if p.strip()]
    para_lens = [len(re.sub(r"\s", "", p)) for p in non_empty_paras]
    if len(para_lens) >= 6:
        avg_len = sum(para_lens) / len(para_lens)
        deviation = sum(abs(l - avg_len) for l in para_lens) / len(para_lens)
        dialogue_ratio = sum(1 for p in non_empty_paras if QUOTE_RE.search(p)) / len(non_empty_paras)
        in_healthy_dialogue_zone = (24 <= avg_len <= 42 and dialogue_ratio >= 0.30)
        if deviation < avg_len * 0.15 and avg_len > 20 and not in_healthy_dialogue_zone:
            hits.append(("ai-para-rhythm-uniform",
                         f"段落节奏均一（平均偏差 {deviation:.0f} 字）",
                         f"平均段落 {avg_len:.0f} 字，偏差仅 {deviation/avg_len*100:.0f}%",
                         "advisory"))

    # 17. 跳过密度（advisory）
    skip_result = scan_skip_density(text, non_ws)
    if skip_result["is_skipping"]:
        hits.append(("ai-skip-density",
                     f"跳过密度过高（{skip_result['scene_jumps']}处场景跳转）",
                     skip_result["evidence"],
                     "advisory"))

    # 18. 段落重复度（advisory）
    rep_result = scan_paragraph_repetition(text)
    if rep_result["has_repetition"]:
        hits.append(("ai-paragraph-repetition",
                     f"跨段落重复（{rep_result['repeated_count']}对）",
                     rep_result["evidence"],
                     "advisory"))

    # 19. 情绪标签直接陈述（advisory，与心理告知互补）
    emotion_labels = re.findall(
        r"(?:他|她|它|这|那)(?:感到了|觉得|感到|感觉到)([^\s，。！？]{2,6})",
        text
    )
    if len(emotion_labels) >= 3:
        hits.append(("ai-emotion-labeling",
                     f"情绪标签直接陈述 {len(emotion_labels)} 处",
                     f"标签词: {', '.join(set(emotion_labels[:5]))}",
                     "advisory"))

    # 20. 镜像场景检测（advisory）
    mirror_count = 0
    for i, para in enumerate(paras):
        if i + 1 < len(paras):
            p1_chars = set(re.sub(r"\s", "", para))
            p2_chars = set(re.sub(r"\s", "", paras[i + 1]))
            if p1_chars and p2_chars:
                overlap = len(p1_chars & p2_chars) / len(p1_chars | p2_chars)
                if overlap > 0.7:
                    mirror_count += 1
    if mirror_count >= 2:
        hits.append(("ai-mirror-scene",
                     f"镜像场景 {mirror_count} 对",
                     "相邻段落用词高度重叠，疑似AI对称结构",
                     "advisory"))

    return hits


def scan_paragraph_repetition(text):
    """v3.2 跨段落重复度检测。

    检测不同段落之间是否存在高度相似的句式或用词，
    超越 scan_structure 中的单句复读，捕捉段落级的模式重复。

    Returns:
        dict: {
            "has_repetition": bool,
            "repeated_count": int,
            "pairs": [(idx1, idx2, similarity)],
            "evidence": str,
        }
    """
    paras = [re.sub(r"\s", "", p) for p in _split_body_paragraphs(text)]
    pairs = []

    for i in range(len(paras)):
        for j in range(i + 1, min(i + 5, len(paras))):  # 只比相邻5段
            p1, p2 = paras[i], paras[j]
            if len(p1) < 15 or len(p2) < 15:
                continue

            # 方法1: 字符集重叠度
            s1, s2 = set(p1), set(p2)
            if not s1 or not s2:
                continue
            char_overlap = len(s1 & s2) / len(s1 | s2)

            # 方法2: 句首模式重复（前4字）
            prefix1 = p1[:4] if len(p1) >= 4 else p1
            prefix2 = p2[:4] if len(p2) >= 4 else p2
            prefix_match = prefix1 == prefix2 and len(prefix1) >= 3

            # 方法3: N-gram 重叠
            ngrams1 = set(p1[k:k+3] for k in range(len(p1) - 2))
            ngrams2 = set(p2[k:k+3] for k in range(len(p2) - 2))
            if ngrams1 and ngrams2:
                ngram_overlap = len(ngrams1 & ngrams2) / len(ngrams1 | ngrams2)
            else:
                ngram_overlap = 0

            similarity = max(char_overlap, ngram_overlap)
            if similarity > 0.6 or prefix_match:
                pairs.append((i, j, round(similarity, 2)))

    repeated_count = len(pairs)
    has_repetition = repeated_count >= 2

    if has_repetition:
        evidence_parts = [f"段{p[0]+1}↔段{p[1]+1}({p[2]:.0%})" for p in pairs[:3]]
        evidence = f"重复段落对: {'; '.join(evidence_parts)}"
    else:
        evidence = ""

    return {
        "has_repetition": has_repetition,
        "repeated_count": repeated_count,
        "pairs": pairs,
        "evidence": evidence,
    }


def scan_skip_density(text, non_ws):
    """v3.2 跳过密度检测：检测事件推进过快（叙述跳过太多细节）。

    指标：
    1. 场景跳转标记密度（——/※/★/---/分割线）
    2. 时间压缩标记密度（几天后/数日后/转眼/不久后/一个月后）
    3. 对话占比过高（>60%时可能缺乏叙述铺垫）
    4. 平均段落长度过短（<30字时可能信息密度过低）

    Returns:
        dict: {
            "is_skipping": bool,
            "scene_jumps": int,
            "time_compressors": int,
            "dialogue_ratio": float,
            "avg_para_len": float,
            "evidence": str,
        }
    """
    kilo = max(non_ws / 1000.0, 0.001)

    # 场景跳转标记
    scene_markers = re.findall(r"(?:^---+$|^※|^★|^◇|^[＝=]{3,}|^-{3,})", text, re.MULTILINE)
    scene_jumps = len(scene_markers)

    # 时间压缩标记
    time_patterns = re.findall(
        r"(?:几天后|数日后|转眼|不久后|一个月后|数月后|半年后|一年后|"
        r"第二天|几天之后|数周后|半年之后|时光飞逝|日子一天天过去)",
        text
    )
    time_compressors = len(time_patterns)

    # 对话占比
    quotes = re.findall(r"「[^」]*」|\"[^\"]*\"", text)
    dialogue_chars = sum(len(re.sub(r"\s", "", q)) for q in quotes)
    dialogue_ratio = dialogue_chars / non_ws * 100 if non_ws else 0

    # 平均段落长度
    paras = [len(re.sub(r"\s", "", p)) for p in text.splitlines() if p.strip()]
    avg_para_len = sum(paras) / len(paras) if paras else 0

    # 判定：场景跳转 ≥3 且时间压缩 ≥2，或对话占比 >65% 且平均段落 <25
    is_skipping = (scene_jumps >= 3 and time_compressors >= 2) or \
                  (dialogue_ratio > 65 and avg_para_len < 25 and non_ws > 500)

    evidence_parts = []
    if scene_jumps:
        evidence_parts.append(f"场景跳转{scene_jumps}处")
    if time_compressors:
        evidence_parts.append(f"时间压缩{time_compressors}处")
    if dialogue_ratio > 50:
        evidence_parts.append(f"对话占比{dialogue_ratio:.0f}%")
    if avg_para_len < 30 and paras:
        evidence_parts.append(f"平均段落{avg_para_len:.0f}字")

    return {
        "is_skipping": is_skipping,
        "scene_jumps": scene_jumps,
        "time_compressors": time_compressors,
        "dialogue_ratio": round(dialogue_ratio, 1),
        "avg_para_len": round(avg_para_len, 1),
        "evidence": "；".join(evidence_parts) if evidence_parts else "",
    }


def degradation_fingerprint(degradation_hits, ai_hits=None):
    """v3.2 退化指纹生成：将退化检测结果编码为可追踪的指纹字符串。

    用于跨章节追踪退化趋势：相同指纹反复出现说明作者未改进。

    Args:
        degradation_hits: scan_degradation() 返回的命中列表
        ai_hits: scan_ai_patterns() 返回的命中列表（可选）

    Returns:
        dict: {
            "fingerprint": str,       # 退化指纹（如 "D:B2,S1,P0,E0,V3"）
            "ai_fingerprint": str,    # AI模式指纹（如 "A:B3,T1,P2"）
            "combined_hash": str,     # 组合哈希（前8位）
            "severity": str,          # "clean" / "light" / "moderate" / "severe"
            "categories": list,       # 触发的类别列表
        }
    """
    # 退化指纹：D:B{n},S{n},P{n},E{n},V{n}
    # B=banned, S=syntax, P=paragraph, E=emotion, V=verb
    deg_counts = {"B": 0, "S": 0, "P": 0, "E": 0, "V": 0}
    deg_map = {
        "degradation-banned": "B",
        "degradation-syntax": "S",
        "degradation-paragraph": "P",
        "degradation-emotion": "E",
        "degradation-verb": "V",
    }
    for h in degradation_hits:
        rule_id = h[0] if isinstance(h, (list, tuple)) else h
        if rule_id in deg_map:
            deg_counts[deg_map[rule_id]] += 1

    fingerprint = f"D:{','.join(f'{k}{v}' for k, v in deg_counts.items())}"

    # AI模式指纹
    ai_counts = {}
    ai_categories = []
    if ai_hits:
        for h in ai_hits:
            rule_id = h[0]
            severity = h[3] if len(h) > 3 else "advisory"
            prefix = "B" if severity == "blocking" else "A"
            short = rule_id.replace("ai-", "")[:3].upper()
            key = f"{prefix}:{short}"
            ai_counts[key] = ai_counts.get(key, 0) + 1
            if rule_id not in ai_categories:
                ai_categories.append(rule_id)

    ai_fingerprint = " ".join(f"{k}({v})" for k, v in sorted(ai_counts.items()))

    # 组合哈希
    combined = fingerprint + "|" + ai_fingerprint
    combined_hash = hashlib.md5(combined.encode("utf-8")).hexdigest()[:8]

    # 严重度判定
    total_deg = sum(deg_counts.values())
    total_blocking = sum(1 for h in (ai_hits or []) if len(h) > 3 and h[3] == "blocking")
    total_advisory = sum(1 for h in (ai_hits or []) if len(h) > 3 and h[3] == "advisory")

    if total_blocking >= 3 or total_deg >= 4:
        severity = "severe"
    elif total_blocking >= 1 or total_deg >= 2 or total_advisory >= 5:
        severity = "moderate"
    elif total_deg >= 1 or total_advisory >= 2:
        severity = "light"
    else:
        severity = "clean"

    return {
        "fingerprint": fingerprint,
        "ai_fingerprint": ai_fingerprint or "A:none",
        "combined_hash": combined_hash,
        "severity": severity,
        "categories": ai_categories,
    }
