"""Graph build, incremental chapter update, and cascade marking."""

import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from common import canonical_read_lock, extract_summary_fields, find_chapter_file
from .constants import CHAPTER_SUMMARY_FILE, GRAPH_FILE, NODE_TYPES, VERSION
from .extractor import _extract_edges_from_summaries, _extract_from_chapter_unlocked, _extract_from_summaries, _refresh_stats, _store_nodes, _summary_chapter_blocks, extract_character_nodes, extract_entity_nodes
from .utils import _edge_view, _graph_edges, _relation_candidates, _replace_source_edges, backup_graph, load_json, read_text, save_json

# =========================================================
# 图谱构建
# =========================================================

def build_graph(
    book_root: Path,
    from_scratch: bool = False,
) -> Dict[str, Any]:
    with canonical_read_lock(book_root):
        return _build_graph_unlocked(book_root, from_scratch)


def _build_graph_unlocked(
    book_root: Path,
    from_scratch: bool = False,
) -> Dict[str, Any]:
    """构建/更新知识图谱。

    Args:
        book_root: 书籍工程根目录
        from_scratch: 是否从头重建（忽略已有图谱）

    Returns:
        图谱字典
    """
    graph_path = book_root / "追踪" / GRAPH_FILE

    existing = None
    if not from_scratch and graph_path.exists():
        existing = load_json(graph_path)

    # 提取角色节点
    char_nodes = extract_character_nodes(book_root)

    # 提取实体节点和边
    entity_nodes, edges = extract_entity_nodes(book_root)

    # 合并节点（去重）
    all_nodes = {}
    for n in char_nodes + entity_nodes:
        nid = n["id"]
        if nid in all_nodes:
            # 合并：保留已有章节信息
            existing_n = all_nodes[nid]
            if n.get("first_appear_chapter"):
                if not existing_n.get("first_appear_chapter") or \
                   n["first_appear_chapter"] < existing_n["first_appear_chapter"]:
                    existing_n["first_appear_chapter"] = n["first_appear_chapter"]
            if n.get("last_updated_chapter"):
                if not existing_n.get("last_updated_chapter") or \
                   n["last_updated_chapter"] > existing_n["last_updated_chapter"]:
                    existing_n["last_updated_chapter"] = n["last_updated_chapter"]
            existing_n["props"].update(n.get("props", {}))
        else:
            all_nodes[nid] = n

    graph = {
        "version": VERSION,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "stats": {
            "total_nodes": len(all_nodes),
            "total_edges": len(edges),
            "node_types": {},
        },
        "nodes": list(all_nodes.values()),
        "edges": edges,
    }

    # 统计节点类型
    type_counts = defaultdict(int)
    for n in all_nodes.values():
        type_counts[n["type"]] += 1
    graph["stats"]["node_types"] = dict(type_counts)

    return graph


def update_chapter(
    book_root: Path,
    chapter: int,
) -> Dict[str, Any]:
    with canonical_read_lock(book_root):
        return _update_chapter_unlocked(book_root, chapter)


def _update_chapter_unlocked(
    book_root: Path,
    chapter: int,
) -> Dict[str, Any]:
    """增量更新：从单章摘要提取实体，替换该章生成的关系候选。

    每章写完后调用，避免全量 rebuild 的代价。
    """
    graph_path = book_root / "追踪" / GRAPH_FILE
    graph = load_json(graph_path)
    if not graph:
        # 图谱不存在，降级为全量构建
        return {
            "ok": False,
            "error": "图谱不存在，请先 build",
            "fallback": "建议先运行: python story_graph.py build",
        }

    # 从单章摘要提取实体和关系
    summary_path = book_root / "追踪" / CHAPTER_SUMMARY_FILE
    text = read_text(summary_path)
    if not text:
        return {"ok": False, "error": "章节摘要文件不存在"}

    # 找到本章摘要块
    chapter_block = next((block for ch_num, block in _summary_chapter_blocks(text)
                          if ch_num == chapter), "")

    if not chapter_block:
        return {"ok": False, "error": f"第{chapter}章摘要未找到"}

    # 从本章摘要提取实体
    new_entities: Dict[str, Any] = {}
    for entity in extract_summary_fields(chapter_block).get("entities", []):
        etype = "item"
        ename = entity
        if ":" in entity:
            etype, ename = entity.split(":", 1)
            etype = etype.strip()
            ename = ename.strip()
        if etype not in NODE_TYPES:
            etype = "item"
        if not ename:
            continue
        if ename not in new_entities:
            new_entities[ename] = {"type": etype, "chapters": []}
        if chapter not in new_entities[ename]["chapters"]:
            new_entities[ename]["chapters"].append(chapter)

    nodes = {n["label"]: n for n in graph.get("nodes", [])}
    added_nodes = updated_nodes = 0
    for name, info in new_entities.items():
        if name in nodes:
            node = nodes[name]
            node["first_appear_chapter"] = min(node.get("first_appear_chapter") or chapter, chapter)
            node["last_updated_chapter"] = max(node.get("last_updated_chapter") or chapter, chapter)
            updated_nodes += 1
        else:
            nodes[name] = {"id": f"{info['type']}_{name}", "type": info["type"], "label": name,
                           "props": {}, "first_appear_chapter": chapter,
                           "last_updated_chapter": chapter, "cascade_pending": False}
            added_nodes += 1
    start = text.index(chapter_block)
    candidates = _relation_candidates(text, list(nodes.values()), chapter,
                                     f"追踪/{CHAPTER_SUMMARY_FILE}", "summary",
                                     start, start + len(chapter_block))
    new_edges = _graph_edges(candidates, list(nodes.values()))
    added_edges, removed_edges = _replace_source_edges(graph, new_edges, "summary", chapter)
    _store_nodes(graph, nodes)
    _refresh_stats(graph)
    save_json(graph_path, graph)
    return {"ok": True, "chapter": chapter, "added_nodes": added_nodes,
            "updated_nodes": updated_nodes, "added_edges": added_edges,
            "removed_edges": removed_edges, "semantic_review_required": True,
            "total_nodes": len(graph["nodes"]), "total_edges": len(graph["edges"]),
            "saved_to": str(graph_path)}


# =========================================================
# 级联标记
# =========================================================

def cascade_mark(
    book_root: Path,
    from_chapter: int,
    change_description: str = "",
) -> Dict[str, Any]:
    """改纲后标记受影响节点。

    将所有 last_updated_chapter >= from_chapter 的节点标记为 cascade_pending=True。
    """
    graph_path = book_root / "追踪" / GRAPH_FILE
    graph = load_json(graph_path)
    if not graph:
        return {"ok": False, "error": "图谱不存在，请先 build"}

    backup_graph(graph_path)

    affected = []
    for node in graph.get("nodes", []):
        last_ch = node.get("last_updated_chapter")
        if last_ch is not None and last_ch >= from_chapter:
            node["cascade_pending"] = True
            affected.append({
                "id": node["id"],
                "label": node["label"],
                "type": node["type"],
                "last_updated": last_ch,
            })

    # 也标记涉及这些节点的边
    affected_ids = {a["id"] for a in affected}
    affected_edges = []
    for edge in graph.get("edges", []):
        if edge["source"] in affected_ids or edge["target"] in affected_ids:
            affected_edges.append(edge)

    graph["cascade"] = {
        "from_chapter": from_chapter,
        "description": change_description,
        "marked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "affected_nodes": len(affected),
        "affected_edges": len(affected_edges),
    }

    save_json(graph_path, graph)

    return {
        "ok": True,
        "affected_nodes": affected,
        "affected_edges_count": len(affected_edges),
        "total_nodes": len(graph.get("nodes", [])),
        "total_edges": len(graph.get("edges", [])),
    }
