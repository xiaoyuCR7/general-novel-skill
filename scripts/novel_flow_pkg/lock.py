# -*- coding: utf-8 -*-
"""lock.py — 幂等回滚机制之执行锁。"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from .constants import FLOW_LOCK_FILE, FLOW_SCRIPT_TIMEOUT, _resolve_facade


def _lock_path(book_dir: Path) -> Path:
    """获取锁文件路径"""
    return book_dir / FLOW_LOCK_FILE


def _is_pid_alive(pid: int) -> bool:
    """检查进程是否存活（跨平台）"""
    try:
        pid_int = int(pid)
        if pid_int <= 0:
            return False
        if sys.platform == "win32":
            import ctypes
            kernel32 = ctypes.windll.kernel32
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            ERROR_ACCESS_DENIED = 5
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid_int)
            if not handle:
                return ctypes.GetLastError() == ERROR_ACCESS_DENIED
            try:
                exit_code = ctypes.c_ulong()
                if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return True
                return exit_code.value == STILL_ACTIVE
            finally:
                kernel32.CloseHandle(handle)
        else:
            # Unix: os.kill(pid, 0) 不发信号只检查
            os.kill(pid_int, 0)
            return True
    except (OSError, ValueError, TypeError, Exception):
        return False


def _lock_is_expired(lock_data: Dict[str, Any]) -> bool:
    """判断锁是否过期"""
    try:
        started_at = lock_data.get("started_at", "")
        if not started_at:
            return True
        started = datetime.fromisoformat(started_at)
        elapsed = (datetime.now() - started).total_seconds()
        return elapsed > FLOW_SCRIPT_TIMEOUT
    except (ValueError, TypeError):
        return True


def acquire_lock(book_dir: Path, command: str, chapter: Optional[int] = None) -> Tuple[bool, str]:
    """获取执行锁。

    Returns:
        (success, message) — 成功返回 (True, "")，失败返回 (False, 原因)
    """
    from chapter_transaction import TransactionError, transaction_lock
    try:
        # Share the prepare critical section: pending check and legacy lock
        # creation must not straddle the new transaction's journal creation.
        with transaction_lock(book_dir):
            return _acquire_lock_inner(book_dir, command, chapter)
    except (TransactionError, OSError) as exc:
        return False, "执行锁冲突: " + str(exc)


def _acquire_lock_inner(book_dir: Path, command: str, chapter: Optional[int]) -> Tuple[bool, str]:
    """Legacy PID/expiry semantics, called only while holding transaction_lock."""
    from chapter_transaction import pending_transaction, recovery_command
    if pending_transaction(book_dir):
        return False, "transaction_incomplete: " + recovery_command(book_dir)
    lock_file = _resolve_facade("_lock_path", _lock_path)(book_dir)

    # 检查锁是否已存在
    if lock_file.exists():
        try:
            lock_data = json.loads(lock_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            lock_data = {}

        status = lock_data.get("status", "")
        pid = lock_data.get("pid")

        if status == "running" and pid is not None:
            if _is_pid_alive(pid):
                cmd_name = lock_data.get("command", "?")
                ch_info = f", chapter={lock_data.get('chapter')}" if lock_data.get("chapter") else ""
                started = lock_data.get("started_at", "?")
                return False, (
                    f"执行锁冲突：进程 PID={pid} 正在执行 {cmd_name}{ch_info}"
                    f"（启动于 {started}）。如确认进程已死，请用 unlock 命令强制清除。"
                )

        # 清除已退出进程或过期的残留锁文件
        try:
            lock_file.unlink()
        except OSError:
            pass

    # 创建锁文件
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    lock_data = {
        "command": command,
        "chapter": chapter,
        "pid": os.getpid(),
        "started_at": datetime.now().isoformat(timespec="seconds"),
        "status": "running",
    }
    try:
        lock_file.write_text(json.dumps(lock_data, ensure_ascii=False, indent=2), encoding="utf-8")
        return True, ""
    except OSError as e:
        return False, f"无法创建锁文件: {e}"


def release_lock(book_dir: Path) -> None:
    """释放执行锁（仅当前持有进程或无效锁时删除锁文件）"""
    from chapter_transaction import TransactionError, transaction_lock
    lock_file = _resolve_facade("_lock_path", _lock_path)(book_dir)
    try:
        with transaction_lock(book_dir):
            if not lock_file.exists():
                return
            try:
                lock_data = json.loads(lock_file.read_text(encoding="utf-8"))
                owner_pid = lock_data.get("pid")
            except (json.JSONDecodeError, OSError):
                owner_pid = None
            if owner_pid is None or owner_pid == os.getpid() or not _is_pid_alive(owner_pid):
                lock_file.unlink()
    except (TransactionError, OSError):
        pass


def force_unlock(book_dir: Path) -> Tuple[bool, str]:
    """强制清除执行锁。

    Returns:
        (success, message)
    """
    lock_file = _resolve_facade("_lock_path", _lock_path)(book_dir)
    if not lock_file.exists():
        return False, "当前无执行锁，无需清除。"
    try:
        lock_data = json.loads(lock_file.read_text(encoding="utf-8"))
        cmd_info = f"{lock_data.get('command', '?')}"
        ch_info = f" chapter={lock_data.get('chapter')}" if lock_data.get("chapter") else ""
        pid_info = f" (PID={lock_data.get('pid', '?')})" if lock_data.get("pid") else ""
        started = lock_data.get("started_at", "?")
        lock_file.unlink()
        return True, f"已清除执行锁：{cmd_info}{ch_info}{pid_info}（启动于 {started}）"
    except (json.JSONDecodeError, OSError) as e:
        try:
            lock_file.unlink()
            return True, f"已清除（无法解析锁文件内容: {e}）"
        except OSError as e2:
            return False, f"无法删除锁文件: {e2}"
