# -*- coding: utf-8 -*-
"""io_verify.py — 安全路径校验、文件读取、上下文包签名校验与文本工具。"""

import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path, PureWindowsPath
from typing import Any, Dict, List, Optional

from common import is_link_or_junction

# =========================================================
# 文件路径工具
# =========================================================

def find_book_dir(path: str) -> Optional[Path]:
    """查找书籍工程目录"""
    p = Path(path)
    if not p.exists():
        print(f"错误：路径不存在 {path}", file=sys.stderr)
        return None
    # 检查是否是书籍工程（含 追踪/ 和 大纲/）
    if (p / "追踪").exists() and (p / "大纲").exists():
        return p
    # 检查子目录
    for child in p.iterdir():
        if child.is_dir() and (child / "追踪").exists():
            return child
    return None


def read_file_safe(path: Path) -> str:
    """安全读取文件"""
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return ""


def _safe_source_path(book_dir: Path, relative: str) -> Path:
    """Accept portable relative file paths only; never follow link components."""
    if (not isinstance(relative, str) or not relative or PureWindowsPath(relative).drive
            or relative.startswith("/") or any(c in relative for c in '\\:<>"|?*')
            or any(ord(c) < 32 for c in relative)):
        raise ValueError("unsafe_source_path")
    parts = relative.split("/")
    if any(p in {"", ".", ".."} or p.rstrip(" .") != p
           or re.match(r"^(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)", p, re.I)
           for p in parts):
        raise ValueError("unsafe_source_path")
    root = Path(book_dir).absolute()
    target = root.joinpath(*parts)
    # Check the book root and every component inside it, in order (book-root
    # links and Windows junctions included). Directories above the book root are
    # the author's own layout (macOS /var, a relocated home, a mounted drive) and
    # are not this check's business. Missing components are handled by the reader.
    chain = [root]
    for part in parts:
        chain.append(chain[-1] / part)
    for current in chain:
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        if is_link_or_junction(info):
            raise ValueError("linked_source_path")
        if current != target and not stat.S_ISDIR(info.st_mode):
            raise ValueError("non_directory_source_parent")
    return target


def _is_link_path(path) -> bool:
    try:
        info = os.lstat(path)
    except (OSError, TypeError, ValueError):
        return False
    return is_link_or_junction(info)


class _ContextReader:
    """One selection's byte snapshot; parsing and fingerprints share each read."""
    def __init__(self, book_dir: Path):
        self.root = Path(book_dir).absolute()
        self.texts = {}
        self.sources = {}
        self.omitted = {}

    def __call__(self, path: Path) -> str:
        relative = path.absolute().relative_to(self.root).as_posix()
        if relative in self.texts:
            return self.texts[relative]
        try:
            safe = _safe_source_path(self.root, relative)
            data = safe.read_bytes()
            content = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        except (OSError, ValueError) as exc:
            self.omitted[relative] = {"path": relative, "reason":
                "missing" if isinstance(exc, FileNotFoundError) else "unreadable_or_unsafe"}
            self.texts[relative] = ""
            return ""
        self.texts[relative] = content
        self.sources[relative] = {"path": relative, "sha256": hashlib.sha256(data).hexdigest(),
                                  "bytes": len(data), "required": False}
        return content

    def optional(self, path: Path, budget: int) -> bool:
        relative = path.absolute().relative_to(self.root).as_posix()
        if budget <= 0:
            self.omitted[relative] = {"path": relative, "reason": "budget"}
            return False
        return bool(self(path).strip())


def _package_sha256(packet: Dict[str, Any]) -> str:
    """Accidental-change detection, not a signature or a semantic truth check."""
    payload = {key: value for key, value in packet.items() if key != "package_sha256"}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def verify_context(book_dir: Path, packet: Any) -> Dict[str, Any]:
    """Verify read sources plus explicit legacy missing-card assumptions."""
    result = {"ready": False, "status": "malformed", "changed": [], "missing": [], "errors": []}
    if not isinstance(packet, dict):
        result["errors"].append("invalid_context_packet")
        return result
    if "source_manifest" not in packet or "package_sha256" not in packet:
        result.update(status="unverified", errors=["context_provenance_missing"])
        return result
    manifest = packet["source_manifest"]
    digest = packet["package_sha256"]
    packet_errors = packet.get("errors", [])
    if (packet.get("ready") is False and manifest == [] and isinstance(packet_errors, list)
            and packet_errors and all(isinstance(e, str) for e in packet_errors)):
        # select 当时就拒绝了（例如事务未完成），这不是包损坏：把原始原因交还给调用方。
        result.update(status="not_ready", errors=["packet_not_ready: " + e for e in packet_errors])
        return result
    if (not isinstance(manifest, list) or not manifest
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or type(packet.get("ready")) is not bool or not isinstance(packet.get("components"), dict)
            or not isinstance(packet.get("errors", []), list)
            or any(not isinstance(e, str) for e in packet.get("errors", []))):
        result["errors"].append("invalid_context_provenance")
        return result
    sources, seen = [], set()
    # Validate the entire manifest before reading even its first source.
    for source in manifest:
        if (not isinstance(source, dict) or not isinstance(source.get("sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", source["sha256"])
                or type(source.get("bytes")) is not int or source["bytes"] < 0
                or type(source.get("required")) is not bool):
            result["errors"].append("invalid_source_manifest")
            return result
        try:
            path = _safe_source_path(book_dir, source.get("path"))
        except (OSError, ValueError) as exc:
            result["errors"].append("invalid_source_path: " + str(exc))
            return result
        key = str(path).casefold()
        if key in seen:
            result["errors"].append("duplicate_source_path")
            return result
        seen.add(key)
        sources.append((source, path))
    card_component = packet["components"].get("character_cards", {})
    if not isinstance(card_component, dict) or not isinstance(card_component.get("state_only", []), list):
        result["errors"].append("invalid_state_only_manifest")
        return result
    absent_cards = []
    for entry in card_component.get("state_only", []):
        if (not isinstance(entry, dict) or not isinstance(entry.get("name"), str)
                or not entry["name"] or any(c in entry["name"] for c in "/\\")
                or entry.get("source") != "追踪/角色状态.md"):
            result["errors"].append("invalid_state_only_manifest")
            return result
        relative = entry.get("missing_card")
        if relative != "设定/角色/" + entry["name"] + ".md":
            result["errors"].append("invalid_state_only_manifest")
            return result
        try:
            path = _safe_source_path(book_dir, relative)
        except (OSError, ValueError) as exc:
            result["errors"].append("invalid_source_path: " + str(exc))
            return result
        key = str(path).casefold()
        if key in seen or not any(s["path"] == entry["source"] and s["required"] for s, _ in sources):
            result["errors"].append("invalid_state_only_manifest")
            return result
        seen.add(key)
        absent_cards.append(relative)
    try:
        actual_digest = _package_sha256(packet)
    except (TypeError, ValueError, OverflowError, RecursionError):
        result["errors"].append("invalid_context_packet")
        return result
    if actual_digest != digest:
        result.update(status="stale", errors=["package_digest_mismatch"])
        return result
    unreadable = False
    for relative in absent_cards:
        try:
            _safe_source_path(book_dir, relative).lstat()
        except FileNotFoundError:
            continue
        except ValueError:
            result["errors"].append("invalid_source_path: " + relative)
            return result
        except OSError:
            unreadable = True
            result["errors"].append("source_unreadable: " + relative)
            continue
        result["changed"].append(relative)
    for source, path in sources:
        try:
            # Recheck links immediately before opening, in case paths changed
            # during manifest validation. This is not an atomic filesystem lock.
            data = _safe_source_path(book_dir, source["path"]).read_bytes()
        except FileNotFoundError:
            result["missing"].append(source["path"])
            continue
        except ValueError:
            result["errors"].append("invalid_source_path: " + source["path"])
            return result
        except OSError:
            unreadable = True
            result["errors"].append("source_unreadable: " + source["path"])
            continue
        if len(data) != source["bytes"] or hashlib.sha256(data).hexdigest() != source["sha256"]:
            result["changed"].append(source["path"])
    result["status"] = ("stale" if result["changed"] or result["missing"] else
                        "unverified" if unreadable else "fresh")
    result["errors"].extend(packet.get("errors", []))
    if not packet["ready"] and not packet.get("errors"):
        result["errors"].append("context_not_ready")
    result["ready"] = result["status"] == "fresh" and packet["ready"] and not result["errors"]
    return result


def count_chars(text: str) -> int:
    """统计非空白字符数"""
    return len(re.sub(r"\s", "", text))


def truncate_text(text: str, max_chars: int, suffix: str = "...") -> str:
    """截断文本到指定字数"""
    chars = count_chars(text)
    if chars <= max_chars:
        return text
    # 按字符截断（保留完整行）
    lines = text.split("\n")
    result = []
    current = 0
    for line in lines:
        line_chars = count_chars(line)
        if current + line_chars > max_chars:
            remaining = max_chars - current
            if remaining > 20:
                ending = suffix[:remaining]
                result.append(line[:remaining - count_chars(ending)] + ending)
            break
        result.append(line)
        current += line_chars
    return "\n".join(result)
