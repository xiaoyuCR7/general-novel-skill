# -*- coding: utf-8 -*-
"""snapshot.py — 幂等回滚机制之快照备份与原子恢复。"""

import hashlib
import json
import os
import re
import shutil
import tempfile
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .constants import FLOW_SNAPSHOT_DIR, FLOW_SNAPSHOT_MAX_KEEP, SNAPSHOT_TRACKING_FILES, _resolve_facade
from .lock import _acquire_lock_inner, release_lock


def _snapshot_dir(book_dir: Path) -> Path:
    """获取快照根目录"""
    return book_dir / FLOW_SNAPSHOT_DIR


def _snapshot_manifest(snapshot_path: Path) -> Tuple[bool, str]:
    """Validate the complete five-table snapshot contract before using it."""
    try:
        manifest = json.loads((snapshot_path / "manifest.json").read_text(encoding="utf-8"))
        files = manifest["files"]
        if not isinstance(files, dict) or set(files) != set(SNAPSHOT_TRACKING_FILES):
            raise ValueError("file manifest mismatch")
        for filename in SNAPSHOT_TRACKING_FILES:
            source = snapshot_path / filename
            if not source.is_file() or files[filename] != hashlib.sha256(source.read_bytes()).hexdigest():
                raise ValueError("hash mismatch: " + filename)
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        return False, "快照完整性校验失败: " + str(exc)
    return True, ""


def create_snapshot(book_dir: Path, cleanup: bool = True) -> Optional[str]:
    """Create a coherent snapshot while sharing the chapter-transaction lock."""
    from chapter_transaction import TransactionError, pending_transaction, transaction_lock
    try:
        with transaction_lock(book_dir):
            if pending_transaction(book_dir):
                return None
            return _create_snapshot_locked(book_dir, cleanup)
    except (TransactionError, OSError):
        return None


def _create_snapshot_locked(book_dir: Path, cleanup: bool = True) -> Optional[str]:
    """创建追踪文件快照。

    Caller must hold ``chapter_transaction.transaction_lock``.

    如同一秒内已存在快照，自动追加序号后缀（_2, _3, ...）以保证唯一。

    Returns:
        快照时间戳字符串（格式: YYYYMMDD_HHMMSS 或 YYYYMMDD_HHMMSS_N），失败返回 None
    """
    tracking_dir = book_dir / "追踪"
    snapshot_root = _snapshot_dir(book_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    snapshot_path = snapshot_root / f"snapshot_{timestamp}"
    snapshot_root.mkdir(parents=True, exist_ok=True)

    # 冲突检测：同一秒内已存在快照则追加序号后缀
    if snapshot_path.exists():
        idx = 2
        while True:
            candidate = snapshot_root / f"snapshot_{timestamp}_{idx}"
            if not candidate.exists():
                timestamp = f"{timestamp}_{idx}"
                snapshot_path = candidate
                break
            idx += 1

    temporary_path = Path(tempfile.mkdtemp(prefix=".snapshot-", dir=str(snapshot_root)))
    try:
        hashes = {}
        for filename in SNAPSHOT_TRACKING_FILES:
            src = tracking_dir / filename
            if not src.is_file():
                return None
            destination = temporary_path / filename
            shutil.copy2(str(src), str(destination))
            hashes[filename] = hashlib.sha256(destination.read_bytes()).hexdigest()
        (temporary_path / "manifest.json").write_text(
            json.dumps({"version": 1, "files": hashes}, ensure_ascii=False, indent=2), encoding="utf-8")
        valid, _ = _snapshot_manifest(temporary_path)
        if not valid:
            return None
        os.replace(str(temporary_path), str(snapshot_path))
    except OSError:
        return None
    finally:
        if temporary_path.exists():
            shutil.rmtree(str(temporary_path), ignore_errors=True)

    if cleanup:
        _cleanup_old_snapshots(snapshot_root)
    return timestamp


def _restore_journal_path(book_dir: Path) -> Path:
    return Path(book_dir).resolve() / ".snapshot-restore.json"


def _write_restore_journal(book_dir: Path, state: Dict[str, Any]) -> None:
    from common import atomic_write_json
    atomic_write_json(_restore_journal_path(book_dir), state)


def _restore_private_child(book_dir: Path, name: str, prefix: str) -> Path:
    root = Path(book_dir).resolve()
    if Path(name).name != name or not name.startswith(prefix):
        raise ValueError("unsafe restore path")
    path = root / name
    if path.is_symlink() or path.resolve().parent != root:
        raise ValueError("unsafe restore path")
    return path


def _recover_interrupted_snapshot_restore(book_dir: Path) -> Tuple[bool, str]:
    """Roll back an unfinished directory swap using its root-level journal."""
    journal_path = _restore_journal_path(book_dir)
    if not journal_path.exists():
        return True, ""
    try:
        state = json.loads(journal_path.read_text(encoding="utf-8"))
        if (set(state) != {"version", "status", "snapshot", "backup", "stage"}
                or state["version"] != 1
                or state["status"] not in {"prepared", "tracking_moved", "installed"}
                or not re.fullmatch(r"\d{8}_\d{6}(?:_\d+)?", state["snapshot"])):
            raise ValueError("invalid restore journal")
        backup = _restore_private_child(book_dir, state["backup"], ".tracking-restore-")
        stage_root = _restore_private_child(book_dir, state["stage"], ".restore-")
        tracking = Path(book_dir).resolve() / "追踪"
        if backup.exists():
            if not backup.is_dir():
                raise ValueError("restore backup is not a directory")
            if tracking.exists():
                quarantine = Path(book_dir).resolve() / (".restore-abandoned-" + uuid.uuid4().hex)
                os.replace(str(tracking), str(quarantine))
                try:
                    os.replace(str(backup), str(tracking))
                except OSError:
                    os.replace(str(quarantine), str(tracking))
                    raise
                shutil.rmtree(str(quarantine), ignore_errors=True)
            else:
                os.replace(str(backup), str(tracking))
        elif not tracking.is_dir():
            raise ValueError("tracking directory and restore backup are both missing")
        if stage_root.exists():
            if stage_root.is_symlink() or not stage_root.is_dir():
                raise ValueError("unsafe restore stage")
            shutil.rmtree(str(stage_root))
        journal_path.unlink()
        return True, "已回滚上次中断的快照恢复"
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return False, "中断恢复日志无法安全处理: " + str(exc)


def _cleanup_old_snapshots(snapshot_root: Path) -> None:
    """清理超出数量上限的最旧快照"""
    if not snapshot_root.exists():
        return
    snapshots = sorted(
        [d for d in snapshot_root.iterdir()
         if d.is_dir() and d.name.startswith("snapshot_")],
        key=lambda d: d.name,
    )
    while len(snapshots) > FLOW_SNAPSHOT_MAX_KEEP:
        oldest = snapshots.pop(0)
        try:
            shutil.rmtree(str(oldest))
        except OSError:
            pass


def list_snapshots(book_dir: Path) -> List[Dict[str, Any]]:
    """列出可用快照。

    Returns:
        快照信息列表，按时间倒序排列
    """
    snapshot_root = _snapshot_dir(book_dir)
    if not snapshot_root.exists():
        return []
    snapshots = []
    for d in sorted(
        [d for d in snapshot_root.iterdir()
         if d.is_dir() and d.name.startswith("snapshot_")],
        key=lambda d: d.name,
        reverse=True,
    ):
        # 从目录名提取时间戳
        ts_str = d.name.replace("snapshot_", "")
        files = [f.name for f in d.iterdir() if f.is_file()]
        snapshots.append({
            "timestamp": ts_str,
            "path": str(d),
            "files": files,
            "file_count": len(files),
        })
    return snapshots


def restore_snapshot(book_dir: Path, timestamp: str) -> Tuple[bool, str]:
    """从指定快照恢复追踪文件。

    恢复前会先创建一个安全网快照（备份当前状态）。

    Args:
        book_dir: 书籍工程目录
        timestamp: 快照时间戳（格式: YYYYMMDD_HHMMSS）

    Returns:
        (success, message)
    """
    if not re.fullmatch(r"\d{8}_\d{6}(?:_\d+)?", timestamp or ""):
        return False, "快照时间戳格式不合法"
    from chapter_transaction import TransactionError, pending_transaction, recovery_command, transaction_lock
    locked = False
    stage_root = backup_dir = None
    try:
        with transaction_lock(book_dir):
            recovered, recovery_error = _resolve_facade("_recover_interrupted_snapshot_restore", _recover_interrupted_snapshot_restore)(book_dir)
            if not recovered:
                return False, recovery_error
            if pending_transaction(book_dir):
                return False, "transaction_incomplete: " + recovery_command(book_dir)
            snapshot_path = _snapshot_dir(book_dir) / f"snapshot_{timestamp}"
            valid, error = _snapshot_manifest(snapshot_path)
            if not valid:
                return False, error
            safety_ts = _create_snapshot_locked(book_dir, cleanup=False)
            if not safety_ts:
                return False, "无法创建恢复前安全快照"
            locked, lock_error = _acquire_lock_inner(book_dir, "rollback", None)
            if not locked:
                return False, lock_error
            tracking_dir = Path(book_dir).resolve() / "追踪"
            stage_root = Path(tempfile.mkdtemp(prefix=".restore-", dir=str(Path(book_dir).resolve())))
            staged_tracking = stage_root / "追踪"
            backup_dir = Path(book_dir).resolve() / (".tracking-restore-" + uuid.uuid4().hex)
            shutil.copytree(str(tracking_dir), str(staged_tracking))
            for filename in SNAPSHOT_TRACKING_FILES:
                shutil.copy2(str(snapshot_path / filename), str(staged_tracking / filename))
            journal = {"version": 1, "status": "prepared", "snapshot": timestamp,
                       "backup": backup_dir.name, "stage": stage_root.name}
            _write_restore_journal(book_dir, journal)
            os.replace(str(tracking_dir), str(backup_dir))
            journal["status"] = "tracking_moved"
            _write_restore_journal(book_dir, journal)
            os.replace(str(staged_tracking), str(tracking_dir))
            journal["status"] = "installed"
            _write_restore_journal(book_dir, journal)
            shutil.rmtree(str(backup_dir))
            _restore_journal_path(book_dir).unlink()
            if stage_root.exists():
                shutil.rmtree(str(stage_root))
            _cleanup_old_snapshots(_snapshot_dir(book_dir))
            return True, (f"已从 snapshot_{timestamp} 原子恢复 {len(SNAPSHOT_TRACKING_FILES)} 个文件: "
                          f"{', '.join(SNAPSHOT_TRACKING_FILES)}"
                          f"（当前状态已安全备份为 snapshot_{safety_ts}）")
    except (TransactionError, OSError, ValueError) as exc:
        try:
            with transaction_lock(book_dir):
                recovered, recovery_error = _resolve_facade("_recover_interrupted_snapshot_restore", _recover_interrupted_snapshot_restore)(book_dir)
        except (TransactionError, OSError) as recovery_lock_error:
            recovered = False
            recovery_error = "无法取得恢复互斥锁: " + str(recovery_lock_error)
        suffix = "" if recovered else "；" + recovery_error
        return False, f"恢复快照失败: {exc}{suffix}"
    finally:
        if stage_root is not None and stage_root.exists() and not _restore_journal_path(book_dir).exists():
            shutil.rmtree(str(stage_root), ignore_errors=True)
        if locked:
            release_lock(book_dir)
