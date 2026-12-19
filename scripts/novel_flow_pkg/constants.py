# -*- coding: utf-8 -*-
"""constants.py — novel_flow_pkg 共享常量与配置。"""

import sys
from pathlib import Path

VERSION = "1.1.0"

# 脚本目录（指向 scripts/，保持与原 scripts/novel_flow.py 的 Path(__file__).parent 一致）
SCRIPTS_DIR = Path(__file__).resolve().parent.parent

_SCRIPT_DIR = SCRIPTS_DIR
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

try:
    from config import (FLOW_LOCK_FILE, FLOW_SNAPSHOT_DIR,
                        FLOW_SNAPSHOT_MAX_KEEP, FLOW_SCRIPT_TIMEOUT,
                        DEFAULT_MIN_CHARS, DEFAULT_MAX_CHARS)
except ImportError:
    FLOW_LOCK_FILE = "追踪/.flow_lock.json"
    FLOW_SNAPSHOT_DIR = "追踪/.snapshots"
    FLOW_SNAPSHOT_MAX_KEEP = 10
    FLOW_SCRIPT_TIMEOUT = 120
    DEFAULT_MIN_CHARS = 2000
    DEFAULT_MAX_CHARS = 4500

# 需要备份的追踪文件列表
SNAPSHOT_TRACKING_FILES = [
    "伏笔台账.md",
    "角色状态.md",
    "章节摘要.md",
    "时间线.md",
    "节奏配额.md",
]


def _resolve_facade(name: str, default):
    """若调用方通过 novel_flow 模块打补丁（mock.patch），优先使用补丁对象。"""
    mod = sys.modules.get("novel_flow")
    if mod is not None:
        return getattr(mod, name, default)
    return default
