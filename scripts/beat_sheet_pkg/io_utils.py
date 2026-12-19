# -*- coding: utf-8 -*-
"""Beat Sheet 文件查找、读写与字数统计工具。"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def find_book_dir(path: str) -> Optional[Path]:
    """查找书籍工程目录，验证存在 大纲 和 追踪 目录。"""
    p = Path(path).expanduser().resolve()
    if not p.exists():
        return None
    if (p / "追踪").exists() and (p / "大纲").exists():
        return p
    for child in p.iterdir():
        if child.is_dir() and (child / "追踪").exists() and (child / "大纲").exists():
            return child
    return None

def read_text(path: Path) -> Optional[str]:
    """安全读取文本文件。"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, PermissionError, OSError):
        return None

def load_json(path: Path, default: Any = None) -> Any:
    """安全加载 JSON 文件。"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default

def save_json(path: Path, data: Any) -> bool:
    """保存 JSON 文件，自动创建父目录。"""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False

def find_outline_file(book_dir: Path, chapter: int) -> Optional[Path]:
    """查找指定章节的章纲文件。

    支持的文件名模式：
      大纲/章纲_第XXX章.md
      大纲/章纲_第XXX章_*.md
    """
    outline_dir = book_dir / "大纲"
    if not outline_dir.exists():
        return None
    # 精确匹配
    for pattern in [
        f"章纲_第{chapter:03d}章.md",
        f"章纲_第{chapter}章.md",
    ]:
        p = outline_dir / pattern
        if p.exists():
            return p
    # 模糊匹配
    for f in outline_dir.glob(f"章纲_第*{chapter}章*.md"):
        match = re.search(rf"第(\d+)章", f.name)
        if match and int(match.group(1)) == chapter:
            return f
    return None

def find_manuscript_file(book_dir: Path, chapter: int) -> Optional[Path]:
    """查找指定章节的正文文件。

    支持的文件名模式：
      正文/第XXX章_*.md
      正文/第XXX章.md
    """
    text_dir = book_dir / "正文"
    if not text_dir.exists():
        return None
    for pattern in [
        f"第{chapter:03d}章_*.md",
        f"第{chapter}章_*.md",
    ]:
        matches = list(text_dir.glob(pattern))
        if matches:
            return matches[0]
    return None

def count_chinese_chars(text: str) -> int:
    """统计文本中的中文字符数（不含标点和空白）。"""
    return len(re.findall(r"[\u4e00-\u9fff]", text))
