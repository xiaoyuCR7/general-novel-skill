"""Text and IO helpers for anti_resolution_guard."""

import os
import re
import sys

from .constants import CHAPTER_NUM_RE, QUOTE_RE

def _ensure_utf8():
    """确保 stdout/stderr 使用 UTF-8 编码。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass


def _read_file(path):
    """安全读取文件，失败返回空字符串。"""
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return f.read()
    except (OSError, ValueError):
        return ""


def strip_dialogue(text):
    """移除文本中的对话内容（引号内），返回叙述域文本。"""
    return QUOTE_RE.sub("", text)


def extract_chapter_number(path_or_text):
    """从文件名或文本中提取章号，找不到返回 None。"""
    # 先尝试当作文件路径处理
    if (isinstance(path_or_text, str)
            and len(path_or_text) < 500
            and "\n" not in path_or_text
            and os.path.exists(path_or_text)):
        base = os.path.basename(path_or_text)
        m = CHAPTER_NUM_RE.search(base)
        if m:
            return int(m.group(1))
    # 尝试从文本首行提取
    if isinstance(path_or_text, str):
        m = CHAPTER_NUM_RE.search(path_or_text[:200])
        if m:
            return int(m.group(1))
    return None


def count_chars_nonws(text):
    """统计非空白字符数。"""
    return sum(1 for c in text if not c.isspace())


def get_location(index, total_len):
    """根据字符位置判断在全文中的位置（开头/中间/结尾）。"""
    if total_len <= 0:
        return "中间"
    ratio = index / total_len
    if ratio < 0.25:
        return "开头"
    elif ratio < 0.75:
        return "中间"
    else:
        return "结尾"


def split_paragraphs(text):
    """按空行分段，返回非空段落列表。"""
    return [p for p in re.split(r"\n\s*\n", text) if p.strip()]



def _find_marker_positions(text, markers):
    """在文本中查找标记词的首次出现位置，返回 [(位置, 标记词)]。"""
    positions = []
    for marker in markers:
        if not marker:
            continue
        idx = 0
        while True:
            pos = text.find(marker, idx)
            if pos == -1:
                break
            positions.append((pos, marker))
            idx = pos + 1
    positions.sort(key=lambda x: x[0])
    return positions
