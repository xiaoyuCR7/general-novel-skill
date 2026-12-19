# -*- coding: utf-8 -*-
"""helpers.py — 书籍目录定位、脚本执行与状态检查工具函数。"""

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .constants import FLOW_SCRIPT_TIMEOUT, SCRIPTS_DIR


def find_book_dir(path: str) -> Optional[Path]:
    """查找书籍工程目录"""
    p = Path(path)
    if not p.exists():
        return None
    if (p / "追踪").exists() and (p / "大纲").exists():
        return p
    for child in p.iterdir():
        if child.is_dir() and (child / "追踪").exists():
            return child
    return None


def read_file_safe(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except Exception:
        return ""


def run_script(script_name: str, args: List[str], book_dir: Optional[Path] = None) -> Tuple[int, str, str]:
    """运行另一个脚本"""
    script_path = SCRIPTS_DIR / script_name
    if not script_path.exists():
        return 1, "", f"脚本不存在: {script_path}"

    cmd = [sys.executable, str(script_path)] + args
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(book_dir) if book_dir else None,
            timeout=FLOW_SCRIPT_TIMEOUT,
        )
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return 1, "", f"脚本执行超时: {script_name}"
    except Exception as e:
        return 1, "", f"脚本执行异常: {e}"


def find_latest_chapter(book_dir: Path) -> int:
    """找到最新已写章节号"""
    text_dir = book_dir / "正文"
    if not text_dir.exists():
        return 0
    max_ch = 0
    for f in text_dir.glob("第*章*.md"):
        match = re.search(r"第(\d+)章", f.name)
        if match:
            ch = int(match.group(1))
            if ch > max_ch:
                max_ch = ch
    return max_ch


def _find_chapter_file(book_dir: Path, chapter: int) -> Optional[Path]:
    """定位第 chapter 章正文文件（兼容 第NNN章_标题.md / 第N章_标题.md 命名）。"""
    text_dir = book_dir / "正文"
    if not text_dir.exists():
        return None
    for f in text_dir.glob("第*章*.md"):
        m = re.search(r"第0*(\d+)章", f.name)
        if m and int(m.group(1)) == chapter:
            return f
    return None


def find_next_chapter_outline(book_dir: Path, current_ch: int) -> Optional[int]:
    """找到下一个有章纲的章节号"""
    outline_dir = book_dir / "大纲"
    if not outline_dir.exists():
        return None
    candidates = []
    for f in outline_dir.glob("章纲_第*章*.md"):
        match = re.search(r"第(\d+)章", f.name)
        if match:
            ch = int(match.group(1))
            if ch > current_ch:
                candidates.append(ch)
    if not candidates:
        return None
    return min(candidates)


def check_gate_passed(book_dir: Path, chapter: int) -> bool:
    """检查指定章节的门禁是否通过"""
    gate_file = book_dir / "追踪" / "门禁" / f"gate_ch{chapter}.json"
    if not gate_file.exists():
        return False
    try:
        data = json.loads(read_file_safe(gate_file))
        return data.get("passed", False)
    except (json.JSONDecodeError, TypeError):
        return False


def check_tracking_sync(book_dir: Path, chapter: int) -> Dict[str, bool]:
    """检查追踪文件是否同步到指定章节"""
    tracking_dir = book_dir / "追踪"
    checks = {}

    # 章节摘要
    summary = read_file_safe(tracking_dir / "章节摘要.md")
    checks["章节摘要"] = f"第{chapter}章" in summary

    # 角色状态
    state = read_file_safe(tracking_dir / "角色状态.md")
    checks["角色状态"] = bool(re.search(rf"第\s*0*{chapter}\s*章", state))

    # 伏笔台账
    foreshadow = read_file_safe(tracking_dir / "伏笔台账.md")
    checks["伏笔台账"] = True  # 伏笔台账不一定每章更新

    # 节奏配额
    rhythm = read_file_safe(tracking_dir / "节奏配额.md")
    checks["节奏配额"] = f"第{chapter}章" in rhythm

    return checks


def check_foreshadow_overdue(book_dir: Path, current_ch: int) -> List[str]:
    """检查超期伏笔"""
    foreshadow_file = book_dir / "追踪" / "伏笔台账.md"
    if not foreshadow_file.exists():
        return []
    content = read_file_safe(foreshadow_file)
    overdue = []
    for line in content.split("\n"):
        if "🔴" in line:
            # 检查回收窗口
            match = re.search(r"第(\d+)-(\d+)章", line)
            if match:
                end_ch = int(match.group(2))
                if end_ch < current_ch:
                    overdue.append(line.strip())
            else:
                overdue.append(line.strip())
    return overdue
