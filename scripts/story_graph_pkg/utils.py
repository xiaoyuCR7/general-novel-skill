"""IO, edge normalization, and relation candidate helpers for story_graph."""

import hashlib
import json
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from common import atomic_write_json
from .constants import EDGE_TYPES, EXTRACTOR, GRAPH_FILE, RELATION_PATTERNS, STRUCTURAL_EDGE_TYPES, _MODIFIERS

# =========================================================
# 工具函数
# =========================================================

def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def read_text(path: Path) -> Optional[str]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, PermissionError, OSError):
        return None


def load_json(path: Path, default: Any = None) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path: Path, data: Any) -> bool:
    return atomic_write_json(path, data)


def backup_graph(path: Path) -> Optional[Path]:
    """备份当前图谱，返回备份路径。"""
    if not path.exists():
        return None
    ts = time.strftime("%Y%m%d_%H%M%S")
    backup = path.with_name(f"{path.stem}_{ts}.bak.json")
    try:
        content = path.read_bytes()
        backup.write_bytes(content)
        return backup
    except OSError:
        return None


def _text_hash(text: str) -> str:
    """Hash decoded UTF-8 text, with Python's universal newline normalization."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _known_mentions(text: str, names, start: int = 0, end: Optional[int] = None) -> list:
    """Longest known names win; aliases must be registered as entities explicitly."""
    names = sorted({n for n in names if n}, key=lambda n: (-len(n), n))
    if not names:
        return []
    pattern = "|".join(re.escape(name) for name in names)
    mentions = []
    for match in re.compile(pattern).finditer(text, start, len(text) if end is None else end):
        # English names inside words are not entity mentions. Chinese has no
        # equivalent word boundary; candidate endpoints are checked separately.
        start, end = match.span()
        if match[0][0].isascii() and start and re.match(r"[A-Za-z0-9_]", text[start - 1]):
            continue
        if match[0][-1].isascii() and end < len(text) and re.match(r"[A-Za-z0-9_]", text[end]):
            continue
        mentions.append(match)
    return mentions


def _endpoint_boundary(text: str, start: int, end: int) -> bool:
    """Conservatively reject unknown names extending a known Chinese name.

    Common grammatical prefixes/suffixes are allowed; this is deliberately not
    segmentation or a claim of full Chinese syntax/alias resolution.
    """
    if start and re.match(r"[\u3400-\u9fff]", text[start - 1]):
        if not re.search(r"(?:如果|假如|要是|倘若|假设|一旦|除非|听说|据说|传闻|声称|谎称|认为|以为|原来|于是|然后|其实|但|若|是|让|由|说|问|的)$", text[:start]):
            return False
    if end < len(text) and re.match(r"[\u3400-\u9fff]", text[end]):
        if not re.match(r"[的了后时并又却便就仍而也才在与和这那]", text[end:]):
            return False
    return True


def _quote_ranges(text: str) -> list:
    pairs = {"“": "”", "‘": "’", "「": "」", "『": "』", '"': '"'}
    stack, ranges = [], []
    for index, char in enumerate(text):
        if stack and char == stack[-1][1]:
            start, _ = stack.pop()
            ranges.append((start, index + 1))
        elif char in pairs:
            stack.append((index, pairs[char]))
    ranges.extend((start, len(text)) for start, _ in stack)
    return ranges


def _relation_candidates(text: str, nodes: list, chapter: int,
                         source_path: str, source_kind: str,
                         start: int = 0, end: Optional[int] = None,
                         source_hash: Optional[str] = None) -> list:
    """Return typed, unconfirmed candidates with exact source spans.

    Spans are zero-based, end-exclusive offsets in the decoded source file.
    The full sentence is kept for semantic review, including negation/quotes.
    """
    end = len(text) if end is None else end
    node_map = {node["label"]: node for node in nodes}
    mentions = _known_mentions(text, node_map, start, end)
    quotes = [(a + start, b + start) for a, b in _quote_ranges(text[start:end])]
    source_hash = source_hash or _text_hash(text)
    candidates = []
    for source, target in zip(mentions, mentions[1:]):
        if source[0] == target[0]:
            continue
        gap = text[source.end():target.start()]
        if len(gap) > 40 or re.search(r"[。！？!?\n，,；;：:]", gap):
            continue
        for between, after, edge_type, source_types, target_types in RELATION_PATTERNS:
            if node_map[source[0]]["type"] not in source_types or node_map[target[0]]["type"] not in target_types:
                continue
            if not re.fullmatch(r"\s*" + _MODIFIERS + between + r"(?:了|过)?\s*", gap):
                continue
            suffix = re.match(r"\s*" + _MODIFIERS + after, text[target.end():end]) if after else None
            if after and not suffix:
                continue
            match_end = target.end() + (suffix.end() if suffix else 0)
            if not _endpoint_boundary(text, source.start(), match_end):
                continue
            # Bound review context by sentence, not by the relation match.
            boundaries = list(re.finditer(r"[。！？!?\n]", text[start:source.start()]))
            sentence_start = start + boundaries[-1].end() if boundaries else start
            stop = re.search(r"[。！？!?\n]", text[match_end:end])
            sentence_end = match_end + stop.end() if stop else end
            context = text[sentence_start:sentence_end]
            semantic_context = context
            if source_kind == "summary":
                semantic_context = re.sub(r"^\s*-\s*(?:\*\*)?[^：:\n*]+(?:\*\*)?\s*[：:]\s*", "", context)
            flags = []
            if re.search(r"[？?]|是否|难道|吗|么[。！!]?$", semantic_context):
                flags.append("question")
            if re.search(r"如果|假如|要是|倘若|假设|一旦|除非|可能|打算|准备|试图|将要|若|想|要|将|会", semantic_context):
                flags.append("hypothetical")
            if re.search(r"不|没|未|并非", semantic_context):
                flags.append("negated")
            if any(a < source.start() < b for a, b in quotes) or re.search(r"听说|据说|传闻|声称|谎称|认为|以为", semantic_context):
                flags.append("quoted_claim")
            candidates.append({
                "source_label": source[0], "target_label": target[0],
                "type": edge_type, "label": EDGE_TYPES[edge_type], "chapter": chapter,
                "status": "unconfirmed", "semantic_review_required": True,
                "assertion_kind": flags[0] if flags else "declarative",
                "context_flags": flags,
                "evidence": {"extractor": EXTRACTOR, "source_kind": source_kind,
                             "source_path": source_path, "chapter": chapter,
                             "source_hash": source_hash, "text": context,
                             "span": [sentence_start, sentence_end],
                             "match_span": [source.start(), match_end]},
            })
            break
    return candidates


def _graph_edges(candidates: list, nodes: list) -> list:
    node_ids = {n["label"]: n["id"] for n in nodes}
    edges = []
    for candidate in candidates:
        edge = dict(candidate)
        edge["source"] = node_ids[edge.pop("source_label")]
        edge["target"] = node_ids[edge.pop("target_label")]
        edge["props"] = {}
        edges.append(edge)
    return edges


def _edge_view(edge: dict, book_root: Path, source_cache: Optional[dict] = None) -> dict:
    """Read legacy data without upgrading an assertion to canon or writing it."""
    view = dict(edge)
    if edge.get("type") in STRUCTURAL_EDGE_TYPES:
        view.setdefault("status", "structural")
        view.setdefault("semantic_review_required", False)
        return view
    view.setdefault("status", "legacy_unconfirmed")
    view.setdefault("semantic_review_required", True)
    evidence = edge.get("evidence") or {}
    if evidence.get("source_path") and evidence.get("source_hash"):
        cache = source_cache if source_cache is not None else {}
        path = evidence["source_path"]
        if path not in cache:
            source = read_text(book_root / path)
            cache[path] = _text_hash(source) if source is not None else None
        view["evidence_status"] = "current" if cache[path] == evidence["source_hash"] else "stale"
        if view["evidence_status"] == "stale":
            view["status"] = "stale"
            view["semantic_review_required"] = True
    else:
        view["evidence_status"] = "unavailable"
    return view


def _replace_source_edges(graph: dict, candidates: list, source_kind: str,
                          chapter: int) -> Tuple[int, int]:
    """Replace only our generated evidence for this source; retain legacy data.

    Deduplication includes the evidence, so separate chapters/claims survive.
    Unattributed legacy edges cannot safely be assigned to a source generator.
    """
    old = graph.get("edges", [])
    replaced, kept = [], []
    for edge in old:
        evidence = edge.get("evidence") or {}
        if (evidence.get("extractor") == EXTRACTOR and
                evidence.get("source_kind") == source_kind and evidence.get("chapter") == chapter):
            replaced.append(edge)
        else:
            kept.append(edge)
    graph["edges"] = kept + candidates
    return (sum(edge not in replaced for edge in candidates),
            sum(edge not in candidates for edge in replaced))
