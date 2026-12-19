# -*- coding: utf-8 -*-
"""summaries.py — 章节摘要解析、近期摘要截取与多章压缩。"""

import re
from pathlib import Path
from typing import Any, Dict, List

from common import SUMMARY_FIELD_NAMES, extract_summary_fields

from .io_verify import count_chars, read_file_safe, truncate_text

# =========================================================
# 章节摘要解析
# =========================================================

def parse_chapter_summaries(book_dir: Path, reader=None) -> List[Dict[str, Any]]:
    """解析章节摘要文件"""
    summary_file = book_dir / "追踪" / "章节摘要.md"
    if not summary_file.exists():
        return []

    content = (reader or read_file_safe)(summary_file)
    chapters = []
    current_chapter = None

    for line in content.split("\n"):
        # 匹配章节标题
        match = re.match(r"#{2,6}\s*第(\d+)章", line)
        if match:
            if current_chapter:
                chapters.append(current_chapter)
            current_chapter = {
                "chapter": int(match.group(1)),
                "raw": line + "\n",
                "char_count": 0,
            }
        elif current_chapter:
            current_chapter["raw"] += line + "\n"

    if current_chapter:
        chapters.append(current_chapter)

    # 计算字数
    for ch in chapters:
        ch["char_count"] = count_chars(ch["raw"])

    return chapters


def get_recent_summaries(chapters: List[Dict], target_chapter: int, count: int = 10) -> List[Dict]:
    """获取目标章节前N章的摘要"""
    recent = [ch for ch in chapters if ch["chapter"] < target_chapter]
    recent.sort(key=lambda x: x["chapter"], reverse=True)
    return recent[:count]


def compress_summaries(chapters: List[Dict], from_ch: int, to_ch: int) -> str:
    """把多章详记压成仍可被机器解析的结构化卷级记忆。"""
    target = [ch for ch in chapters if from_ch <= ch["chapter"] <= to_ch]
    target.sort(key=lambda x: x["chapter"])

    if not target:
        return f"第{from_ch}-{to_ch}章无摘要数据。"

    aliases = {
        "发生了什么": ("发生了什么", "章节摘要", "一句话", "概要"),
        "状态变化": ("状态变化", "人物变化"),
        "伏笔进出": ("伏笔进出", "伏笔变化"),
        "关键实体": ("关键实体",),
        "时间约束": ("时间约束", "时间锚点"),
    }

    def values(raw, names):
        labels = "|".join(re.escape(name) for name in names)
        matches = re.findall(
            r"^\s*(?:[-*]\s*)?(?:\*\*)?(?:" + labels
            + r")(?:\*\*)?\s*[：:]\s*(.+?)\s*$", raw, re.MULTILINE)
        return [value.strip() for value in matches if value.strip()]

    collected = {field: [] for field in aliases}
    for ch in target:
        raw = ch.get("raw", "")
        chapter_events = []
        for field, names in aliases.items():
            field_values = values(raw, names)
            for value in field_values:
                collected[field].append(f"第{ch['chapter']}章 {value}")
            if field == "发生了什么":
                chapter_events.extend(field_values)
        if not chapter_events:
            body = "\n".join(raw.splitlines()[1:]).strip()
            if body:
                collected["发生了什么"].append(
                    f"第{ch['chapter']}章 {truncate_text(body, 160)}")

    lines = [f"## 第{from_ch}-{to_ch}章 回顾压缩"]
    lines.append(f"- 来源章节：{from_ch}-{to_ch}")
    for field in ("发生了什么", "状态变化", "伏笔进出", "关键实体", "时间约束"):
        value = "；".join(dict.fromkeys(collected[field])) or "N/A"
        lines.append(f"- {field}：{value}")
    return "\n".join(lines)
