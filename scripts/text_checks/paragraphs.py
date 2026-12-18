# -*- coding: utf-8 -*-
"""paragraphs.py — 字符统计、对白剥离、段落切分与结尾分类。"""

import re

from .rules import (
    ACTION_WORDS,
    CJK_RE,
    FORMULA_TAG_RE,
    QUOTE_RE,
    SKIP_MARKER,
    SUBLIMATION_PHRASES,
    SUMMARY_WORDS,
    TAG_AFTER_QUOTE_RE,
    TAG_BEFORE_QUOTE_RE,
    TAG_VERB_END_RE,
)


def count_chars(text):
    """返回 (非空白字符数, 汉字数)。网文平台字数口径一般接近前者。"""
    non_ws = len(re.sub(r"\s", "", text))
    cjk = len(CJK_RE.findall(text))
    return non_ws, cjk



def dialogue_tags(text):
    """返回全文对话标签片段列表（如「他沉声道」「她说」），含引号前后两种位置。"""
    chunks = [m.group(1) for m in TAG_BEFORE_QUOTE_RE.finditer(text)]
    chunks += [m.group(1) for m in TAG_AFTER_QUOTE_RE.finditer(text)]
    return [c.strip() for c in chunks if TAG_VERB_END_RE.search(c.strip())]


def formula_dialogue_tags(text):
    """对话标签中带固定语气修饰的公式化标签。"""
    return [t for t in dialogue_tags(text) if FORMULA_TAG_RE.search(t)]


def strip_dialogue(line):
    """把行内引号对话替换为占位符，返回叙述域文本。"""
    return QUOTE_RE.sub("「」", line)


def narration_len(text):
    """叙述域可见字数（去空白与引号内容）。"""
    return len(re.sub(r"\s", "", strip_dialogue(text)))


def has_skip_marker(text):
    """首 5 行内含豁免标记则整章跳过。"""
    head = "\n".join(text.splitlines()[:5])
    return SKIP_MARKER in head


def is_title_line(idx, line):
    """首行且形如 markdown 标题或「第X章/回/节 …」视为标题行（工程词豁免）。"""
    if idx != 1:
        return False
    s = line.strip()
    if s.startswith("#"):
        return True
    return (
        len(s) <= 45
        and not re.search(r"[。！？]", s)
        and bool(
            re.match(
                r"^第\s*[一二三四五六七八九十百千万两零〇0-9]+\s*[章回节](?:$|[\s：:、·—\-_\u3000])",
                s,
            )
        )
    )



def _split_body_paragraphs(text):
    """按空行或单换行切分正文段落，自动剔除首行章节标题。"""
    lines = text.splitlines()
    if lines and is_title_line(1, lines[0]):
        lines = lines[1:]
    body = "\n".join(lines)
    blank_paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    if len(blank_paras) >= 2:
        return blank_paras
    return [ln.strip() for ln in body.splitlines() if ln.strip()]


def _char_ngrams(text, n):
    """返回定长字符 n-gram 集合（长度不足时返回空集）。"""
    if len(text) < n:
        return set()
    return {text[i:i + n] for i in range(len(text) - n + 1)}


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)



def get_last_paragraph(text):
    """取末段（最后一个非空段落，按空行分段）。

    v2.1 修复：无空行分段的长文本（每行一段的网文常见形态）取最后 3 行，
    避免把全文开头当作「末段预览」。
    """
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paras:
        return ""
    last = paras[-1].strip()
    if len(paras) == 1 or len(last) > 300:
        lines = [ln for ln in last.splitlines() if ln.strip()]
        if len(lines) > 3:
            last = "\n".join(lines[-3:]).strip()
    return last


def classify_ending(last_para):
    """判定末段类型：感慨/总结 vs 动作/场景。"""
    has_summary = any(p in last_para for p in SUBLIMATION_PHRASES)
    has_summary_word = any(w in last_para for w in SUMMARY_WORDS)
    has_action = any(w in last_para for w in ACTION_WORDS)
    if has_summary or has_summary_word:
        return "感慨/总结"
    if has_action:
        return "动作/场景"
    return "未明确"
