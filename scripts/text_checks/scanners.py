# -*- coding: utf-8 -*-
"""scanners.py — 核心文本扫描器（禁词、抽象词、毒句式、段落习惯、密度、结构与台账）。"""

import re
from collections import Counter

from .paragraphs import (
    _char_ngrams,
    _jaccard,
    _split_body_paragraphs,
    classify_ending,
    count_chars,
    formula_dialogue_tags,
    get_last_paragraph,
    is_title_line,
    narration_len,
    strip_dialogue,
)
from .rules import (
    ABSTRACT_MIN_HITS,
    ABSTRACT_PER_KILO,
    ABSTRACT_SUMMARY_KEYWORDS,
    ABSTRACT_SUMMARY_PARA_MIN,
    ABSTRACT_SUMMARY_PATTERNS,
    ACTION_LIST_MIN_HITS,
    ACTION_LIST_MIN_SEPARATORS,
    ACTION_LIST_SENT_MIN,
    ACTION_LIST_VERBS,
    BARE_CONTRAST_MIN_HITS,
    BARE_CONTRAST_PATTERN,
    BARE_CONTRAST_PER_KILO,
    BODY_CLICHE_MIN_HITS,
    BODY_CLICHE_PATTERN,
    BODY_CLICHE_PER_KILO,
    CAUSAL_CHAIN_MIN,
    CAUSAL_MARKERS_RE,
    DIALOGUE_TAG_RE,
    EMOTION_WORDS,
    FORMULA_MIN_HITS,
    FORMULA_PER_KILO,
    FORMULA_WORDS,
    GATE_C_PATTERNS,
    GATE_G_PATTERNS,
    LONG_PARA_CHARS,
    METAPHOR_MIN_HITS,
    METAPHOR_PATTERN,
    METAPHOR_PER_KILO,
    META_LEAK_PATTERNS,
    MICRO_TIC_MIN_HITS,
    MICRO_TIC_PARA_MIN,
    MICRO_TIC_PARA_PATTERN,
    MICRO_TIC_PATTERN,
    MICRO_TIC_PER_KILO,
    NARRATOR_GLOSS_MIN_HITS,
    NARRATOR_GLOSS_PATTERNS,
    NARRATOR_GLOSS_PER_KILO,
    ONE_LINE_PARA_MAX_CHARS,
    ONE_LINE_PARA_MIN_HITS,
    ONE_LINE_PARA_RATIO,
    QUOTE_EMPHASIS_MIN_HITS,
    QUOTE_EMPHASIS_PARA_MIN,
    QUOTE_EMPHASIS_PARA_RE,
    QUOTE_EMPHASIS_PER_KILO,
    QUOTE_EMPHASIS_RE,
    QUOTE_RE,
    REASONING_MIN_HITS,
    REASONING_PATTERN,
    REASONING_PER_KILO,
    REFUSAL_PATTERNS,
    REPEAT_MIN_COUNT,
    REPEAT_MIN_LEN,
    STUTTER_MAX_SENT,
    STUTTER_MIN_RUN,
    SUBJ_VERB_RE,
    SUBLIMATION_PHRASES,
    TENSION_ADVERB_MIN_HITS,
    TENSION_ADVERB_PATTERN,
    TENSION_ADVERB_PER_KILO,
    EN_STRAIGHT_QUOTE_RE,
    TOXIC_PATTERNS,
    classify_no_only_severity,
    TRAILER_ENDING_PATTERNS,
    TRAILER_SUMMARY_PATTERNS,
    _ABSTRACT_WORD_RE,
)
from .whitelist import find_non_whitelisted_spans, is_style_exempt


def scan_lines(lines, words, whitelist=None, style_exemptions=None):
    """逐行扫描禁用词与毒句式（叙述/对话分域）。

    返回 (banned_hits, toxic_hits)：
      banned_hits = [(行号, 命中词, 行内容, severity)]
      toxic_hits  = [(行号, rule_id, 标签, 匹配串, 行内容, severity)]
    叙述域 = blocking，对话域 = advisory；命中白名单的禁用词跳过。
    """
    whitelist = whitelist or set()
    banned_hits = []
    toxic_hits = []
    for i, line in enumerate(lines, 1):
        narration = strip_dialogue(line)
        for w in words:
            if w in narration:
                if not find_non_whitelisted_spans(w, narration, whitelist):
                    continue
                banned_hits.append((i, w, line.strip(), "blocking"))
            elif w in line:  # 仅对话内命中
                if not find_non_whitelisted_spans(w, line, whitelist):
                    continue
                banned_hits.append((i, w, line.strip(), "advisory"))
        for pat, rule_id, label in TOXIC_PATTERNS:
            if is_style_exempt(i, line, rule_id, style_exemptions):
                continue
            narration_counts = Counter()
            seen_narration_spans = set()
            for m in pat.finditer(narration):
                span = (m.start(), m.end())
                if span in seen_narration_spans:
                    continue
                seen_narration_spans.add(span)
                txt = m.group(0)
                narration_counts[txt] += 1
                sev = (
                    classify_no_only_severity(narration, m.start(), m.end())
                    if rule_id == "no-only"
                    else "blocking"
                )
                toxic_hits.append((i, rule_id, label, txt, line.strip(), sev))
            seen_line_spans = set()
            for m2 in pat.finditer(line):
                span = (m2.start(), m2.end())
                if span in seen_line_spans:
                    continue
                seen_line_spans.add(span)
                txt = m2.group(0)
                if narration_counts[txt] > 0:
                    narration_counts[txt] -= 1
                    continue
                toxic_hits.append((i, rule_id, label, txt, line.strip(), "advisory"))
    return banned_hits, toxic_hits



def scan_abstract_words(lines):
    """扫描叙述域中泄漏的现代抽象/职场术语（对话域豁免）。

    返回 [(行号, 命中词, 行内容, "advisory"), ...]。
    """
    hits = []
    for i, line in enumerate(lines, 1):
        narration = strip_dialogue(line)
        for m in _ABSTRACT_WORD_RE.finditer(narration):
            hits.append((i, m.group(0), line.strip(), "advisory"))
    return hits


def scan_gate_c(lines):
    """Gate C 心理告知机器检测（叙述域），返回 [(行号, 标签, 匹配串, 行内容)]。"""
    hits = []
    for i, line in enumerate(lines, 1):
        narration = strip_dialogue(line)
        for pat, label in GATE_C_PATTERNS:
            for m in pat.finditer(narration):
                hits.append((i, label, m.group(0), line.strip()))
    return hits


def scan_blocking_patterns(lines, style_exemptions=None):
    """Gate G / 工程词泄漏 / 拒绝语（叙述域 blocking）。

    返回 [(行号, rule_id, 标签, 匹配串, 行内容)]。标题行豁免工程词。
    """
    hits = []
    for i, line in enumerate(lines, 1):
        narration = strip_dialogue(line)
        seen_blocking_spans = set()
        for pat, rule_id, label in GATE_G_PATTERNS + REFUSAL_PATTERNS:
            if is_style_exempt(i, line, rule_id, style_exemptions):
                continue
            for m in pat.finditer(narration):
                key = (rule_id, m.start(), m.end())
                if key not in seen_blocking_spans:
                    seen_blocking_spans.add(key)
                    hits.append((i, rule_id, label, m.group(0), line.strip()))
        if is_title_line(i, line):
            continue
        seen_meta_spans = set()
        for pat, rule_id, label in META_LEAK_PATTERNS:
            for m in pat.finditer(narration):
                key = (rule_id, m.start(), m.end())
                if key not in seen_meta_spans:
                    seen_meta_spans.add(key)
                    hits.append((i, rule_id, label, m.group(0), line.strip()))
    return hits


def scan_trailer(text):
    """预告式收尾 / 章尾状态总结（文末窗口 blocking），返回 [(标签, 匹配串)]。"""
    tail = strip_dialogue(text[-160:])
    hits = []
    seen_trailer_spans = set()
    for pat, rule_id, label in TRAILER_ENDING_PATTERNS + TRAILER_SUMMARY_PATTERNS:
        for m in pat.finditer(tail):
            key = (rule_id, m.start(), m.end())
            if key not in seen_trailer_spans:
                seen_trailer_spans.add(key)
                hits.append((label, m.group(0)))
    return hits


def scan_paragraph_tics(text):
    """v3.0 段落级 AI 模式检测（advisory，7 类）。

    返回 [(rule_id, 标签, 证据说明)]。检测维度：
      微动作复读 / 抽象总结复读 / 套词密度 / 解释链密度 /
      监控动作清单 / 引号强调滥用。
    （工程词泄漏扩展由 scan_blocking_patterns 处理。）
    """
    hits = []
    paras = _split_body_paragraphs(text)

    # 1. 段落级微动作复读（段内「了下/了一下」≥3 次）
    micro_paras = []
    for p in paras:
        narration = strip_dialogue(p)
        cnt = len(MICRO_TIC_PARA_PATTERN.findall(narration))
        if cnt >= MICRO_TIC_PARA_MIN:
            micro_paras.append((cnt, p))
    if micro_paras:
        micro_paras.sort(key=lambda x: -x[0])
        worst_cnt, worst_para = micro_paras[0]
        preview = worst_para.strip().replace("\n", " ")
        preview = preview if len(preview) <= 50 else preview[:47] + "..."
        hits.append(("micro-tic-para", "段落级微动作复读（段内「了下/了一下」≥3 次，电报体指纹）",
                     f"{len(micro_paras)} 段触发，最高 {worst_cnt} 次/段：{preview}"))

    # 2. 段落级抽象总结复读（段内关键词 ≥2 个）
    abs_paras = []
    for p in paras:
        narration = strip_dialogue(p)
        found_kw = [kw for kw in ABSTRACT_SUMMARY_KEYWORDS if kw in narration]
        if len(found_kw) >= ABSTRACT_SUMMARY_PARA_MIN:
            abs_paras.append((found_kw, p))
    if abs_paras:
        all_kws = sorted({kw for kws, _ in abs_paras for kw in kws})
        preview = abs_paras[0][1].strip().replace("\n", " ")
        preview = preview if len(preview) <= 50 else preview[:47] + "..."
        hits.append(("abstract-summary-para", "段落级抽象总结复读（段内≥2个拔高关键词）",
                     f"{len(abs_paras)} 段触发，关键词：{'、'.join(all_kws[:6])}：{preview}"))

    # 3. 套词密度（15 个比喻套词的段落密度）
    kilo = max(narration_len(text) / 1000.0, 0.001)
    formula_total = 0
    for w in FORMULA_WORDS:
        formula_total += text.count(w)
    if formula_total >= FORMULA_MIN_HITS and formula_total / kilo >= FORMULA_PER_KILO:
        hits.append(("formula-density", "套词密度过高（仿佛/似乎/宛如等15词成片复现）",
                     f"命中 {formula_total} 处 / {kilo:.1f} 千字（阈值 ≥{FORMULA_MIN_HITS} 且 ≥{FORMULA_PER_KILO}/千字）"))

    # 4. 解释链密度（连续 ≥3 句含因果/解释标记）
    worst_chain = 0
    worst_chain_sent = ""
    for p in paras:
        narration = strip_dialogue(p)
        sents = [s for s in re.split(r"[。！？!?…]+", narration) if s.strip()]
        run = 0
        local_max = 0
        local_sent = ""
        for s in sents:
            if CAUSAL_MARKERS_RE.search(s):
                run += 1
                if run > local_max:
                    local_max = run
                    local_sent = s.strip()
            else:
                run = 0
        if local_max > worst_chain:
            worst_chain = local_max
            worst_chain_sent = local_sent
    if worst_chain >= CAUSAL_CHAIN_MIN:
        preview = worst_chain_sent if len(worst_chain_sent) <= 50 else worst_chain_sent[:47] + "..."
        hits.append(("causal-chain-tic", "解释链密度过高（连续≥3句含因果/解释标记）",
                     f"最长连续 {worst_chain} 句：{preview}"))

    # 5. 监控动作清单（连续 ≥3 句「主语+动词」同一句式开头）
    worst_action = 0
    worst_action_preview = ""
    for p in paras:
        narration = strip_dialogue(p)
        # 按句号/逗号切分句首检测
        sents = re.split(r"[。！？!?…，,]+", narration)
        sents = [s.strip() for s in sents if s.strip()]
        run = 0
        local_max = 0
        local_sent = ""
        for s in sents:
            if SUBJ_VERB_RE.match(s):
                run += 1
                if run > local_max:
                    local_max = run
                    local_sent = s
            else:
                run = 0
        if local_max > worst_action:
            worst_action = local_max
            worst_action_preview = local_sent
    if worst_action >= ACTION_LIST_SENT_MIN:
        preview = worst_action_preview if len(worst_action_preview) <= 50 else worst_action_preview[:47] + "..."
        hits.append(("action-sent-list", "监控动作清单（连续≥3句「主语+动词」同一句式开头）",
                     f"最长连续 {worst_action} 句：{preview}"))

    # 6. 引号强调滥用（同一自然段内引号内容 ≥4 个且非对话）
    worst_qe_para = None
    worst_qe_count = 0
    for p in paras:
        qe_hits = []
        for m in QUOTE_EMPHASIS_PARA_RE.finditer(p):
            # 排除对话：引号后紧跟对话标签
            tail = p[m.end():m.end() + 6]
            if DIALOGUE_TAG_RE.search(tail):
                continue
            qe_hits.append(m.group(0))
        if len(qe_hits) >= QUOTE_EMPHASIS_PARA_MIN and len(qe_hits) > worst_qe_count:
            worst_qe_count = len(qe_hits)
            worst_qe_para = qe_hits
    if worst_qe_para:
        preview = "、".join(worst_qe_para[:4])
        hits.append(("quote-emphasis-para", "引号强调滥用（同一自然段内引号内容≥4个且非对话）",
                     f"单段 {worst_qe_count} 个强调引号：{preview}"))

    return hits


def scan_density(text, non_ws):
    """密度型 advisory 检测（叙述域）。

    返回 [(rule_id, 标签, 证据说明)]。证据说明给出命中数与阈值，便于人工判断。
    """
    narration = strip_dialogue(text)
    kilo = max(narration_len(text) / 1000.0, 0.001)
    hits = []

    # 抽象总结
    found = 0
    for pat in ABSTRACT_SUMMARY_PATTERNS:
        found += len(pat.findall(narration))
    if found >= ABSTRACT_MIN_HITS and found / kilo >= ABSTRACT_PER_KILO:
        hits.append(("abstract-summary-tic", "抽象总结密度过高",
                     f"命中 {found} 处 / {kilo:.1f} 千字（阈值 ≥{ABSTRACT_MIN_HITS} 且 ≥{ABSTRACT_PER_KILO}/千字）"))

    # 微动作复读
    micro = len(MICRO_TIC_PATTERN.findall(narration))
    if micro >= MICRO_TIC_MIN_HITS and micro / kilo >= MICRO_TIC_PER_KILO:
        hits.append(("micro-action-tic", "微动作复读（V了下/了一下 高密度，电报体指纹）",
                     f"命中 {micro} 处 / {kilo:.1f} 千字（阈值 ≥{MICRO_TIC_MIN_HITS} 且 ≥{MICRO_TIC_PER_KILO}/千字）"))

    # 比喻密度
    meta = len(METAPHOR_PATTERN.findall(narration))
    if meta >= METAPHOR_MIN_HITS and meta / kilo >= METAPHOR_PER_KILO:
        hits.append(("metaphor-density-tic", "比喻密度过高（像/仿佛/如同 成片复现）",
                     f"命中 {meta} 处 / {kilo:.1f} 千字（阈值 ≥{METAPHOR_MIN_HITS} 且 ≥{METAPHOR_PER_KILO}/千字）"))

    # 解释链密度
    chain = len(REASONING_PATTERN.findall(narration))
    if chain >= REASONING_MIN_HITS and chain / kilo >= REASONING_PER_KILO:
        hits.append(("reasoning-chain-tic", "解释链密度过高（知道/明白/这意味着 聚集）",
                     f"命中 {chain} 处 / {kilo:.1f} 千字（阈值 ≥{REASONING_MIN_HITS} 且 ≥{REASONING_PER_KILO}/千字）"))

    # 无「而」的否定对比
    bare = len(BARE_CONTRAST_PATTERN.findall(narration))
    if bare >= BARE_CONTRAST_MIN_HITS and bare / kilo >= BARE_CONTRAST_PER_KILO:
        hits.append(("bare-contrast-tic", "否定对比成片（不是A，是B 反复出现）",
                     f"命中 {bare} 处 / {kilo:.1f} 千字（阈值 ≥{BARE_CONTRAST_MIN_HITS} 且 "
                     f"≥{BARE_CONTRAST_PER_KILO}/千字）；只保留真正区分事实或纠正误判的"))

    # 叙述者点评
    gloss = sum(len(pat.findall(narration)) for pat in NARRATOR_GLOSS_PATTERNS)
    if gloss >= NARRATOR_GLOSS_MIN_HITS and gloss / kilo >= NARRATOR_GLOSS_PER_KILO:
        hits.append(("narrator-gloss-tic", "叙述者点评密度过高（演完再替读者总结/归纳/点题）",
                     f"命中 {gloss} 处 / {kilo:.1f} 千字（阈值 ≥{NARRATOR_GLOSS_MIN_HITS} 且 "
                     f"≥{NARRATOR_GLOSS_PER_KILO}/千字）；动作或后果已交付的意思不再复述，人物当场的推断保留"))

    # 一行一段
    narr_lines = narration.split("\n")
    if narr_lines and is_title_line(1, narr_lines[0]):
        narr_lines = narr_lines[1:]
    narr_paras = [re.sub(r"\s", "", p) for p in narr_lines]
    narr_paras = [p for p in narr_paras if p and "「」" not in p]
    short_paras = [p for p in narr_paras if len(p) <= ONE_LINE_PARA_MAX_CHARS]
    if (len(short_paras) >= ONE_LINE_PARA_MIN_HITS
            and len(short_paras) / len(narr_paras) >= ONE_LINE_PARA_RATIO):
        hits.append(("one-line-paragraph-tic", "一行一段过多（叙述被切成大量极短段落）",
                     f"叙述段 {len(narr_paras)} 段中 {len(short_paras)} 段不超过 {ONE_LINE_PARA_MAX_CHARS} 字"
                     f"（阈值 ≥{ONE_LINE_PARA_MIN_HITS} 段且占比 ≥{int(ONE_LINE_PARA_RATIO * 100)}%）；"
                     "读数、感叹和点题句并回相邻段落，只在真正的峰值单独成行"))

    # 身体反应套词
    body = BODY_CLICHE_PATTERN.findall(narration)
    if len(body) >= BODY_CLICHE_MIN_HITS and len(body) / kilo >= BODY_CLICHE_PER_KILO:
        hits.append(("body-cliche-tic", "身体反应套词密度过高（指节发白/瞳孔一缩/深吸一口气…）",
                     f"命中 {len(body)} 处 / {kilo:.1f} 千字（阈值 ≥{BODY_CLICHE_MIN_HITS} 且 "
                     f"≥{BODY_CLICHE_PER_KILO}/千字）；删无功能的或直写，不换另一个身体动作"))

    # 高压动作副词套词
    tension = TENSION_ADVERB_PATTERN.findall(narration)
    if len(tension) >= TENSION_ADVERB_MIN_HITS and len(tension) / kilo >= TENSION_ADVERB_PER_KILO:
        hits.append(("tension-adverb-tic", "高压动作副词套词密度过高（猛地/死死地/骤然/瞬间…）",
                     f"命中 {len(tension)} 处 / {kilo:.1f} 千字（阈值 ≥{TENSION_ADVERB_MIN_HITS} 且 "
                     f"≥{TENSION_ADVERB_PER_KILO}/千字）；删去副词改用具体动作与物理后果"))

    # 引号强调（对话行豁免）
    qe = 0
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        for m in QUOTE_EMPHASIS_RE.finditer(s):
            tail = s[m.end():].strip()
            head = s[:m.start()].strip()
            # 引号后紧跟对话标签（说/问/道…）或引号前是标签动词 → 对话，跳过
            if DIALOGUE_TAG_RE.search(tail[:4]) or re.search(r"[说问喊道答叫骂吼哭笑]$", head):
                continue
            qe += 1
    if qe >= QUOTE_EMPHASIS_MIN_HITS and qe / kilo >= QUOTE_EMPHASIS_PER_KILO:
        hits.append(("quote-emphasis-tic", "引号强调滥用（叙述里短词加引号）",
                     f"命中 {qe} 处 / {kilo:.1f} 千字（阈值 ≥{QUOTE_EMPHASIS_MIN_HITS} 且 ≥{QUOTE_EMPHASIS_PER_KILO}/千字）"))

    return hits



def scan_structure(text, max_avg_para=52.0, plain_text=False):
    """结构型 advisory 检测：碎句号 / 长段落 / 平均段长 / 动作清单 / 复读句 / 末段重复 / Markdown残留 / 截断。

    返回 [(rule_id, 标签, 证据说明)]。
    """
    hits = []
    body_paras = _split_body_paragraphs(text)
    paras = body_paras

    # 长段落
    long_paras = [p for p in paras if len(re.sub(r"\s", "", p)) > LONG_PARA_CHARS]
    if long_paras:
        worst = max(len(re.sub(r"\s", "", p)) for p in long_paras)
        hits.append(("long-paragraph", "长段落（建议按镜头断段）",
                     f"{len(long_paras)} 段超 {LONG_PARA_CHARS} 字，最长 {worst} 字"))

    # 竖屏阅读均段长偏高（advisory）
    if max_avg_para > 0 and len(body_paras) >= 8:
        total_body_non_ws = sum(len(re.sub(r"\s", "", p)) for p in body_paras)
        if total_body_non_ws >= 500:
            avg_para_len = total_body_non_ws / len(body_paras)
            if avg_para_len > max_avg_para:
                hits.append((
                    "dense-paragraphs",
                    "平均段落偏长（竖屏阅读偏稠密）",
                    f"正文 {len(body_paras)} 段，均段长 {avg_para_len:.1f} 字"
                    f"（阈值 >{max_avg_para:.0f} 字；参考：网文长篇 28–42 字、短篇 24–36 字，严肃/文学向按文风锚豁免）",
                ))

    # 碎句号：跨全文的叙述短句连排
    sents = []
    for line in text.splitlines():
        narration = strip_dialogue(line).strip()
        if not narration:
            continue
        for s in re.split(r"[。！？!?…]+", narration):
            s = s.strip("，,、；;：: \t")
            if s:
                sents.append(s)
    run = 0
    worst_run = 0
    for s in sents:
        if len(s) <= STUTTER_MAX_SENT:
            run += 1
            worst_run = max(worst_run, run)
        else:
            run = 0
    if worst_run >= STUTTER_MIN_RUN:
        # v3.1 双门槛：短句字数占比 ≥60% 才报电报体（降低对话密集章节误报）
        short_chars = sum(len(s) for s in sents[:worst_run] if len(s) <= STUTTER_MAX_SENT)
        total_chars_in_run = sum(len(s) for s in sents[:worst_run]) or 1
        short_ratio = short_chars / total_chars_in_run
        if short_ratio >= 0.60:
            hits.append(("period-stutter", "碎句号电报体（连续短叙述句无呼吸）",
                         f"最长连排 {worst_run} 句（每句 ≤{STUTTER_MAX_SENT} 字，短句占比 {short_ratio:.0%}，阈值 ≥60%）"))
        else:
            hits.append(("period-stutter-advisory", "碎句号倾向（短句连排但短句字数占比未达门槛）",
                         f"最长连排 {worst_run} 句，但短句字数占比 {short_ratio:.0%} < 60%，可能是对话密集而非电报体"))

    # 动作清单（逐段判定，取最严重一段作证；证据窗口定位到动词密集区）
    worst = None
    for p in paras:
        narration = strip_dialogue(p)
        verbs = ACTION_LIST_VERBS.findall(narration)
        seps = len(re.findall(r"[，,、]", narration))
        if len(verbs) >= ACTION_LIST_MIN_HITS and seps >= ACTION_LIST_MIN_SEPARATORS:
            score = len(verbs) + seps
            if worst is None or score > worst[0]:
                worst = (score, len(verbs), seps, p.strip())
    if worst:
        _, nv, ns, para = worst
        m_first = ACTION_LIST_VERBS.search(strip_dialogue(para))
        start = max(m_first.start() - 10, 0) if m_first else 0
        window = para[start:start + 60]
        preview = window if len(window) <= 60 else window[:57] + "..."
        hits.append(("action-list-tic", "监控摄像头式动作清单（步骤表，缺视角温度）",
                     f"单段动作动词 {nv} 个 / 逗号 {ns} 个：{preview}"))

    # 复读句
    counter = {}
    for s in sents:
        if len(s) >= REPEAT_MIN_LEN:
            counter[s] = counter.get(s, 0) + 1
    repeated = [(s, c) for s, c in counter.items() if c >= REPEAT_MIN_COUNT]
    if repeated:
        repeated.sort(key=lambda x: -x[1])
        s, c = repeated[0]
        preview = s if len(s) <= 30 else s[:27] + "..."
        hits.append(("repeat-sentence", "复读句（同句反复出现）",
                     f"「{preview}」出现 {c} 次（共 {len(repeated)} 句复读）"))

    # 末两段疑似同义重复收尾（advisory）
    if len(body_paras) >= 3:
        clean_re = re.compile(r"[\s，,。！？!?；;：:、“”\"‘’'「」『』（）()—…·\-]+")
        p1 = clean_re.sub("", body_paras[-2])
        p2 = clean_re.sub("", body_paras[-1])
        if len(p1) >= 12 and len(p2) >= 12:
            char_j = _jaccard(set(p1), set(p2))
            bi_j = _jaccard(_char_ngrams(p1, 2), _char_ngrams(p2, 2))
            tri_j = _jaccard(_char_ngrams(p1, 3), _char_ngrams(p2, 3))
            if char_j >= 0.45 or bi_j >= 0.30 or tri_j >= 0.20:
                hits.append((
                    "tail-repeat-ending",
                    "末两段疑似重复收尾",
                    f"末两段字词重叠偏高（字符 {char_j:.0%} / 二元词 {bi_j:.0%}），检查是否重复写了同义收尾",
                ))

    # 正文 Markdown 残留（advisory）
    raw_lines = text.splitlines()
    start_idx = 0 if (plain_text or not (raw_lines and is_title_line(1, raw_lines[0]))) else 1
    md_hits = []
    md_heading_re = re.compile(r"^\s*#{1,6}\s*\S")
    md_bold_re = re.compile(r"\*\*[^*\n]{1,40}\*\*")
    md_code_re = re.compile(r"`[^`\n]{1,40}`")
    for idx in range(start_idx, len(raw_lines)):
        ln = raw_lines[idx]
        if md_heading_re.match(ln) or md_bold_re.search(ln) or md_code_re.search(ln):
            preview = ln.strip()
            if len(preview) > 28:
                preview = preview[:25] + "..."
            md_hits.append((idx + 1, preview))
    if md_hits:
        hits.append((
            "markdown-residue",
            "正文残留 Markdown 标记",
            f"命中 {len(md_hits)} 处（如第{md_hits[0][0]}行：{md_hits[0][1]}）；纯文本交付可用 normalize_punct.py --strip-markdown 清理",
        ))

    # 英文直引号混入中文正文（advisory）
    sq_hits = []
    for idx, ln in enumerate(raw_lines, 1):
        for m in EN_STRAIGHT_QUOTE_RE.finditer(ln):
            sq_hits.append((idx, m.group(0)))
    if sq_hits:
        preview = sq_hits[0][1]
        if len(preview) > 24:
            preview = preview[:21] + "..."
        hits.append((
            "en-straight-quote",
            "英文直引号混入中文正文（建议改为中文弯引号“”或「」）",
            f"命中 {len(sq_hits)} 处（如第{sq_hits[0][0]}行：{preview}）",
        ))

    # 结尾截断
    tail_lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if tail_lines:
        last = tail_lines[-1]
        if last and last[-1] not in "。！？!?\"”’」』…—~":
            hits.append(("truncation", "结尾疑似截断（末行无终止标点）",
                         f"末行：{last if len(last) <= 40 else last[:37] + '...'}"))

    return hits



def scan_gate_f(text):
    """Gate F 结尾升华检测，返回 (是否命中, 命中短语列表, 末段类型, 末段预览)。"""
    last = get_last_paragraph(text)
    if not last:
        return False, [], "未明确", ""
    hit_phrases = [p for p in SUBLIMATION_PHRASES if p in last]
    ending_type = classify_ending(last)
    flat = last.replace("\n", " / ")
    preview = flat if len(flat) <= 60 else flat[:57] + "..."
    return bool(hit_phrases), hit_phrases, ending_type, preview


def check_ledger(ledger_path, current_chapter):
    """解析伏笔台账四态表，返回 (超期FAIL列表, 临近WARN列表)。

    依赖台账模板的分节标题（🔴/🟡/🟢/✅ 或 超期/活跃/长线/已回收）
    与表格列序：🟡 表第 4 列为「预期回收」。
    """
    with open(ledger_path, "r", encoding="utf-8-sig") as f:
        text = f.read()

    section = None
    fails, warns = [], []
    for line in text.splitlines():
        h = re.match(r"^#{1,4}\s*(.+)", line)
        if h:
            t = h.group(1)
            if "🔴" in t or "超期" in t:
                section = "overdue"
            elif "🟡" in t or "活跃" in t:
                section = "active"
            elif "🟢" in t or "长线" in t:
                section = "long"
            elif "✅" in t or "已回收" in t:
                section = "done"
            else:
                section = None
            continue
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells or not cells[0] or cells[0] == "ID" or set(cells[0]) <= set("-: "):
            continue
        fid = cells[0]
        if section == "overdue":
            fails.append(f"{fid}：台账中已标 🔴 超期，尚未处理")
        elif section == "active":
            expect = cells[3] if len(cells) > 3 else ""
            if "卷" in expect:  # 跨卷计划不按章号判定
                continue
            m = re.search(r"\d+", expect)
            if not m:
                continue
            n = int(m.group())
            if n < current_chapter:
                fails.append(f"{fid}：预期第{n}章回收，当前第{current_chapter}章，已超期 {current_chapter - n} 章")
            elif n - current_chapter <= 5:
                warns.append(f"{fid}：预期第{n}章回收，临近窗口（还剩 {n - current_chapter} 章）")
    return fails, warns
