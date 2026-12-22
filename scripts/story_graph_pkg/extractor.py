"""Node and edge extractors for story_graph."""

import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from common import canonical_read_lock, extract_summary_fields, find_chapter_file, load_char_names
from .constants import CHAPTER_SUMMARY_FILE, CHARACTER_STATE_FILE, ENTITY_INDEX_FILE, GRAPH_FILE, NODE_TYPES
from .utils import (
    _known_mentions, _relation_candidates, _replace_source_edges,
    _graph_edges, _text_hash, backup_graph, load_json, read_text, save_json,
)

# =========================================================
# 节点提取
# =========================================================

def extract_character_nodes(
    book_root: Path,
) -> List[Dict[str, Any]]:
    """从角色状态文件提取角色节点。"""
    nodes = []
    char_state_path = book_root / "追踪" / CHARACTER_STATE_FILE
    text = read_text(char_state_path)
    if not text:
        return nodes

    # 解析角色状态文件的 ## 角色名 节
    sections = re.split(r"\n## ", text)
    for sec in sections[1:]:  # 跳过第一个（可能是前言）
        lines = sec.strip().split("\n", 1)
        name = lines[0].strip()
        status = lines[1].strip()[:200] if len(lines) > 1 else ""

        node_id = f"char_{name}"
        nodes.append({
            "id": node_id,
            "type": "character",
            "label": name,
            "props": {"status_snippet": status},
            "first_appear_chapter": None,
            "last_updated_chapter": None,
            "cascade_pending": False,
        })

    return nodes


def extract_entity_nodes(
    book_root: Path,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """从 entity_index.json 和章节摘要提取非角色节点和边。"""
    nodes = _entity_nodes(book_root)
    return nodes, _extract_edges_from_summaries(book_root, nodes)


def _entity_nodes(book_root: Path) -> list:
    """Load the entity registry without extracting every summary's relations."""
    nodes = []

    # 从 entity_index.json 提取实体
    entity_index = load_json(book_root / "追踪" / ENTITY_INDEX_FILE, {})
    if isinstance(entity_index, dict) and "entities" in entity_index:
        entities = entity_index.get("entities", {})
        chapter_entities = entity_index.get("chapter_entities", {})
    else:
        # entity_index.py 实际写入 flat {实体名: [章节号]}；保留 nested legacy schema。
        entities = entity_index if isinstance(entity_index, dict) else {}
        chapter_entities = {}

    if not entities:
        # 从章节摘要回退提取
        entities, chapter_entities = _extract_from_summaries(book_root)

    # 创建节点
    for entity_name, info in entities.items():
        if isinstance(info, dict):
            etype = info.get("type", "item")
            chapters = info.get("chapters", [])
        else:
            etype = "item"
            chapters = list(info) if isinstance(info, list) else []

        if etype not in NODE_TYPES:
            etype = "item"

        node_id = f"{etype}_{entity_name}"
        nodes.append({
            "id": node_id,
            "type": etype,
            "label": entity_name,
            "props": {},
            "first_appear_chapter": min(chapters) if chapters else None,
            "last_updated_chapter": max(chapters) if chapters else None,
            "cascade_pending": False,
        })

    return nodes


def _extract_from_summaries(
    book_root: Path,
) -> Tuple[Dict[str, Any], Dict[str, List[int]]]:
    """从章节摘要回退提取实体。"""
    entities: Dict[str, Any] = {}
    chapter_entities: Dict[str, List[int]] = defaultdict(list)

    summary_path = book_root / "追踪" / CHAPTER_SUMMARY_FILE
    text = read_text(summary_path)
    if not text:
        return entities, chapter_entities

    for ch_num, block in _summary_chapter_blocks(text):
        for entity in extract_summary_fields(block).get("entities", []):
            etype = "item"
            ename = entity
            if ":" in entity:
                etype, ename = entity.split(":", 1)
                etype = etype.strip()
                ename = ename.strip()
            if not ename:
                continue
            if ename not in entities:
                entities[ename] = {"type": etype, "chapters": []}
            if ch_num not in entities[ename]["chapters"]:
                entities[ename]["chapters"].append(ch_num)

    return entities, dict(chapter_entities)


def _extract_edges_from_summaries(
    book_root: Path,
    nodes: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Extract review candidates with spans in the original summary file."""
    text = read_text(book_root / "追踪" / CHAPTER_SUMMARY_FILE)
    if not text:
        return []
    candidates = []
    offset = 0
    source_hash = _text_hash(text)
    for chapter, block in _summary_chapter_blocks(text):
        start = text.index(block, offset)
        offset = start + len(block)
        candidates.extend(_relation_candidates(
            text, nodes, chapter, f"追踪/{CHAPTER_SUMMARY_FILE}",
            "summary", start, offset, source_hash))
    return _graph_edges(candidates, nodes)


def _summary_chapter_blocks(text: str) -> List[Tuple[int, str]]:
    """枚举 h2/h3 章节摘要块，兼容文件首行即章节标题。"""
    entries = list(re.finditer(r"^#{2,3}\s*第\s*(\d+)\s*章.*$", text or "", re.M))
    blocks = []
    for idx, match in enumerate(entries):
        end = entries[idx + 1].start() if idx + 1 < len(entries) else len(text)
        blocks.append((int(match.group(1)), text[match.start():end]))
    return blocks


# =========================================================
# v1.1 从正文直接提取（不依赖章节摘要）
# =========================================================

def extract_from_chapter(
    book_root: Path,
    chapter: int,
) -> Dict[str, Any]:
    with canonical_read_lock(book_root):
        return _extract_from_chapter_unlocked(book_root, chapter)


def _extraction_nodes(book_root: Path) -> list:
    """Use registered names only; do not discover aliases from relation text."""
    graph = load_json(book_root / "追踪" / GRAPH_FILE, {}) or {}
    nodes = {n["label"]: dict(n) for n in graph.get("nodes", [])}
    for node in _entity_nodes(book_root) + extract_character_nodes(book_root):
        nodes.setdefault(node["label"], node)
    for name in load_char_names(book_root):
        node = nodes.setdefault(name, {"id": f"char_{name}", "label": name, "type": "character"})
        node["type"] = "character"
    world = read_text(book_root / "设定" / "世界观.md") or ""
    pattern = r"(?:地点|城市|区域|地域|国家)(?:\*\*)?\s*[：:]\s*([^\n，。；]+)"
    for match in re.finditer(pattern, world):
        name = match[1].strip()
        if name:
            nodes.setdefault(name, {"id": f"location_{name}", "label": name, "type": "location"})
    return list(nodes.values())


def _extract_from_chapter_unlocked(
    book_root: Path,
    chapter: int,
) -> Dict[str, Any]:
    """Read prose and emit unconfirmed relation candidates, never canon."""
    chapter_file = find_chapter_file(book_root, chapter)
    if chapter_file is None:
        return {"chapter": chapter, "error": "章节文件不存在", "characters_found": [],
                "locations_found": [], "new_edges": [], "text_length": 0}
    text = chapter_file.read_text(encoding="utf-8")
    nodes = _extraction_nodes(book_root)
    mentions = {m[0] for m in _known_mentions(text, [n["label"] for n in nodes])}
    found = [n for n in nodes if n["label"] in mentions]
    source_path = chapter_file.relative_to(book_root).as_posix()
    return {
        "chapter": chapter, "file": chapter_file.name,
        "characters_found": sorted(n["label"] for n in found if n["type"] == "character"),
        "locations_found": sorted(n["label"] for n in found if n["type"] == "location"),
        "new_edges": _relation_candidates(text, nodes, chapter, source_path, "prose"),
        "text_length": len(re.sub(r"\s", "", text)),
        "source_hash": _text_hash(text), "source_path": source_path,
        "semantic_review_required": True,
    }


def extract_and_update(
    book_root: Path,
    chapter: int,
) -> Dict[str, Any]:
    """Replace this chapter's generated candidates while holding the canon lock."""
    with canonical_read_lock(book_root):
        extracted = _extract_from_chapter_unlocked(book_root, chapter)
        if "error" in extracted:
            return {"ok": False, "error": extracted["error"], "chapter": chapter}
        graph_path = book_root / "追踪" / GRAPH_FILE
        graph = load_json(graph_path)
        if not graph:
            return {"ok": False, "error": "图谱不存在，请先 build", "chapter": chapter}
        nodes = {n["label"]: n for n in graph.get("nodes", [])}
        needed = set(extracted["characters_found"] + extracted["locations_found"])
        for edge in extracted["new_edges"]:
            needed.update((edge["source_label"], edge["target_label"]))
        added_nodes = 0
        for node in _extraction_nodes(book_root):
            label = node["label"]
            if label not in needed:
                continue
            if label not in nodes:
                nodes[label] = {**node, "props": node.get("props", {}),
                                "first_appear_chapter": chapter,
                                "last_updated_chapter": chapter, "cascade_pending": False}
                added_nodes += 1
            else:
                current = nodes[label]
                current["first_appear_chapter"] = min(current.get("first_appear_chapter") or chapter, chapter)
                current["last_updated_chapter"] = max(current.get("last_updated_chapter") or chapter, chapter)
        new_edges = _graph_edges(extracted["new_edges"], list(nodes.values()))
        added_edges, removed_edges = _replace_source_edges(graph, new_edges, "prose", chapter)
        _store_nodes(graph, nodes)
        _refresh_stats(graph)
        save_json(graph_path, graph)
        return {"ok": True, "chapter": chapter, "added_nodes": added_nodes,
                "added_edges": added_edges, "removed_edges": removed_edges,
                "total_nodes": len(graph["nodes"]), "total_edges": len(graph["edges"]),
                "semantic_review_required": True, "saved_to": str(graph_path)}


def _refresh_stats(graph: dict) -> None:
    graph["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    type_counts = defaultdict(int)
    for node in graph["nodes"]:
        type_counts[node["type"]] += 1
    graph["stats"] = {"total_nodes": len(graph["nodes"]), "total_edges": len(graph["edges"]),
                      "node_types": dict(type_counts)}


def _store_nodes(graph: dict, nodes_by_label: dict) -> None:
    # Old graphs may already contain two IDs for one label. Keep those IDs so
    # legacy edges remain resolvable; updates reuse an ID and add no duplicates.
    by_id = {n["id"]: n for n in graph.get("nodes", [])}
    by_id.update({n["id"]: n for n in nodes_by_label.values()})
    graph["nodes"] = list(by_id.values())
