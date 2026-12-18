# -*- coding: utf-8 -*-
"""whitelist.py — 词表/白名单加载、按字符偏移豁免与文风锚豁免。"""

import json
import os
from pathlib import Path

from .paragraphs import strip_dialogue
from .rules import (
    BUILTIN_PHRASE_WHITELIST,
    GATE_G_PATTERNS,
    STYLE_EXEMPT_RULES,
    TOXIC_PATTERNS,
)


def load_wordlist(path):
    """加载禁用词表。v3.0：! 前缀的行作为豁免词单独返回。

    返回 (禁用词列表, 豁免词集合)。! 前缀的行不进入禁用词，而是加入豁免词集合。
    """
    words = []
    exemptions = set()
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            w = line.strip()
            if not w or w.startswith("#"):
                continue
            if w.startswith("!"):
                ex = w[1:].strip()
                if ex:
                    exemptions.add(ex)
            else:
                words.append(w)
    return words, exemptions


def auto_wordlists(chapter_path):
    """自动发现书籍工程里的题材专属词表：正文/禁用词.txt、设定/禁用词.txt。"""
    d = os.path.dirname(os.path.abspath(chapter_path))
    candidates = [
        os.path.join(d, "禁用词.txt"),
        os.path.join(d, os.pardir, "设定", "禁用词.txt"),
    ]
    found, seen = [], set()
    for c in candidates:
        c = os.path.normpath(c)
        if c not in seen and os.path.isfile(c):
            found.append(c)
            seen.add(c)
    return found


def find_whitelist(chapter_path):
    """从章节文件所在目录向上查找书籍工程根目录的 .deslop-whitelist。"""
    d = os.path.dirname(os.path.abspath(chapter_path))
    seen = set()
    while d and d not in seen:
        seen.add(d)
        candidate = os.path.join(d, ".deslop-whitelist")
        if os.path.isfile(candidate):
            return candidate
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return None


def load_whitelist(path):
    words = set()
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            w = line.strip()
            if w and not w.startswith("#"):
                words.add(w)
    return words


def _whitelisted_spans(word, line, whitelist):
    """返回 line 中所有覆盖 word 的白名单复合短语字符区间 [(start, end), ...]。"""
    spans = []
    if not line or not word:
        return spans
    for wl in BUILTIN_PHRASE_WHITELIST.union(whitelist or ()):
        if len(wl) <= len(word) or word not in wl or wl not in line:
            continue
        start = 0
        while True:
            idx = line.find(wl, start)
            if idx == -1:
                break
            spans.append((idx, idx + len(wl)))
            start = idx + 1
    return spans


def find_non_whitelisted_spans(word, line, whitelist=None):
    """返回 line 中未被白名单复合词区间覆盖的 word 命中位置 [(start, end), ...]。"""
    if not line or not word:
        return []
    if whitelist and word in whitelist:
        return []
    wl_spans = _whitelisted_spans(word, line, whitelist)
    hits = []
    start = 0
    while True:
        idx = line.find(word, start)
        if idx == -1:
            break
        end = idx + len(word)
        if not any(ws <= idx and end <= we for ws, we in wl_spans):
            hits.append((idx, end))
        start = idx + 1
    return hits


def is_whitelisted(word, line, whitelist):
    """判断一处禁用词命中是否被白名单豁免（按字符区间 span 精准判断）。

    仅当 word 自身在 whitelist 中，或 line 中每一处 word 出现都被更长的
    白名单复合短语区间覆盖时返回 True；同行若另有未豁免命中则返回 False。
    """
    if whitelist and word in whitelist:
        return True
    if word not in line:
        return False
    return len(find_non_whitelisted_spans(word, line, whitelist)) == 0



def load_style_exemptions(chapter_path, lines):
    """Validate this book's policy and return only exact, actually hit records.

    No ancestor search: chapters belong directly to the book's 正文 directory.
    A policy never exempts author words, meta leaks, refusal, or whole chapters.
    """
    chapter = Path(chapter_path).resolve()
    if chapter.parent.name != "正文":
        return []
    policy = chapter.parent.parent / "设定" / "文风豁免.json"
    if not policy.exists():
        return []
    data = json.loads(policy.read_text(encoding="utf-8-sig"))
    if (not isinstance(data, dict) or type(data.get("version")) is not int
            or data["version"] != 1 or not isinstance(data.get("exemptions"), list)):
        raise ValueError("文风豁免必须为 version=1、exemptions 数组的对象")
    applied = []
    for record in data["exemptions"]:
        if (not isinstance(record, dict)
                or any(not isinstance(record.get(key), str) or not record[key].strip()
                       for key in ("chapter", "text", "rule", "reason", "authority"))
                or type(record.get("line")) is not int or record["line"] < 1
                or record["rule"] not in STYLE_EXEMPT_RULES):
            raise ValueError("文风豁免记录须有章名、正整数行号、原文、允许的规则、理由及作者授权依据")
        lineno = record["line"]
        if (record["chapter"] != chapter.name or lineno > len(lines)
                or record["text"] != lines[lineno - 1]):
            continue
        line = lines[lineno - 1]
        narration = strip_dialogue(line)
        # Toxic rules scan both domains; Gate G scans narration only.
        hit = any(rule == record["rule"] and (pat.search(narration) or pat.search(line))
                  for pat, rule, _ in TOXIC_PATTERNS)
        hit = hit or any(rule == record["rule"] and pat.search(narration)
                         for pat, rule, _ in GATE_G_PATTERNS)
        if hit and record not in applied:
            applied.append(record)
    return applied


def is_style_exempt(lineno, line, rule, style_exemptions):
    """Match the exact original line, never its stripped/normalized preview."""
    if rule not in STYLE_EXEMPT_RULES:
        return False
    return any(record["line"] == lineno and record["text"] == line
               and record["rule"] == rule for record in (style_exemptions or []))
