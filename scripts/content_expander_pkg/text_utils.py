# -*- coding: utf-8 -*-
"""text_utils.py — 文本加载、分段、字符统计与对话提取工具函数。"""

from pathlib import Path
import re
import sys
from typing import List


def load_text(file_path: str) -> str:
    """加载文本文件"""
    p = Path(file_path)
    if not p.exists():
        print(f"错误：文件不存在 {file_path}", file=sys.stderr)
        sys.exit(1)
    return p.read_text(encoding="utf-8")


def split_paragraphs(text: str) -> List[str]:
    """分割段落"""
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    return paragraphs


def count_chars(text: str) -> int:
    """统计非空白字符数"""
    return len(re.sub(r"\s", "", text))


def count_chinese_chars(text: str) -> int:
    """统计汉字数"""
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def extract_dialogues(text: str) -> List[str]:
    """提取对话"""
    return re.findall(r'[「"「][^」"」]+[」"」]', text)


def calculate_dialogue_ratio(text: str) -> float:
    """计算对话占比"""
    total = count_chars(text)
    if total == 0:
        return 0.0
    dialogues = extract_dialogues(text)
    dialogue_chars = sum(count_chars(d) for d in dialogues)
    return dialogue_chars / total


def keyword_density(text: str, keywords: List[str]) -> float:
    """计算关键词密度（关键词出现次数 / 总字符数）"""
    total = count_chars(text)
    if total == 0:
        return 0.0
    count = sum(text.count(kw) for kw in keywords)
    return count / total
