"""Graph query, Mermaid export, and impact analysis."""

from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from common import find_chapter_file
from .constants import EDGE_TYPES, ENTITY_INDEX_FILE, GRAPH_FILE, NODE_TYPES
from .extractor import _extraction_nodes
from .utils import _edge_view, _graph_edges, _known_mentions, _text_hash, ensure_dir, load_json, read_text

# =========================================================
# 查询
# =========================================================

def query_graph(
    book_root: Path,
    node_label: str,
    depth: int = 1,
) -> Dict[str, Any]:
    """查询节点及其邻接关系。

    Args:
        book_root: 书籍工程根目录
        node_label: 节点标签（模糊匹配）
        depth: 查询深度（1=直接邻居，2=邻居的邻居）

    Returns:
        查询结果
    """
    graph_path = book_root / "追踪" / GRAPH_FILE
    graph = load_json(graph_path)
    if not graph:
        return {"ok": False, "error": "图谱不存在，请先 build"}

    # 查找匹配节点
    matched = []
    for node in graph.get("nodes", []):
        if node_label.lower() in node["label"].lower():
            matched.append(node)

    if not matched:
        return {"ok": True, "matched": [], "message": f"未找到匹配 '{node_label}' 的节点"}

    # 查找邻接边
    result_nodes = []
    result_edges = []
    source_cache = {}
    seen_edges = set()
    visited = set()

    for m in matched:
        visited.add(m["id"])
        result_nodes.append(m)

    current_depth = 0
    frontier = set(visited)

    while current_depth < depth:
        next_frontier = set()
        for edge_index, edge in enumerate(graph.get("edges", [])):
            src = edge["source"]
            tgt = edge["target"]
            if src in frontier or tgt in frontier:
                if edge_index not in seen_edges:
                    seen_edges.add(edge_index)
                    result_edges.append(_edge_view(edge, book_root, source_cache))
                if src not in visited:
                    next_frontier.add(src)
                if tgt not in visited:
                    next_frontier.add(tgt)

        # 添加新发现的节点
        node_map = {n["id"]: n for n in graph.get("nodes", [])}
        for nid in next_frontier:
            if nid in node_map and nid not in visited:
                result_nodes.append(node_map[nid])
                visited.add(nid)

        frontier = next_frontier
        current_depth += 1

    return {
        "ok": True,
        "query": node_label,
        "depth": depth,
        "matched": [{"id": m["id"], "label": m["label"], "type": m["type"]} for m in matched],
        "nodes": result_nodes,
        "edges": result_edges,
        "total_related": len(result_nodes),
        "semantic_review_required": any(e.get("semantic_review_required") for e in result_edges),
    }


# =========================================================
# Mermaid 导出
# =========================================================

def export_mermaid(book_root: Path, output_path: Optional[Path] = None) -> str:
    """导出图谱为 Mermaid 格式。

    Returns:
        Mermaid 文本
    """
    graph_path = book_root / "追踪" / GRAPH_FILE
    graph = load_json(graph_path)
    if not graph:
        return "graph TD\n  A[图谱不存在]"

    lines = ["graph TD"]
    lines.append("  %% 知识图谱 — 自动生成于 " + graph.get("updated_at", ""))
    lines.append("")

    # 节点定义
    type_styles = {
        "character": "[/%s/]",
        "event": "[%s]",
        "location": "[(%s)]",
        "item": "([%s])",
        "faction": "{{%s}}",
        "secret": "[\"%s\"]",
        "rule": "{%s}",
    }

    node_ids = {}
    for i, node in enumerate(graph.get("nodes", [])):
        nid = node["id"]
        safe_id = f"n{i}"
        node_ids[nid] = safe_id
        style = type_styles.get(node["type"], "[%s]")
        label = node["label"]
        cascade = " ⚠" if node.get("cascade_pending") else ""
        lines.append(f"  {safe_id}{style % (label + cascade)}")

    lines.append("")

    # Relation labels and uncertainty are visible even for legacy graphs.
    source_cache = {}
    status_labels = {"unconfirmed": "未确认·需语义复核", "legacy_unconfirmed": "旧图谱·未确认",
                     "stale": "来源已变更·需重新提取"}
    for edge in graph.get("edges", []):
        src = node_ids.get(edge["source"])
        tgt = node_ids.get(edge["target"])
        if src and tgt:
            view = _edge_view(edge, book_root, source_cache)
            parts = [edge.get("label", edge.get("type", ""))]
            if edge.get("chapter"):
                parts.append(f"Ch{edge['chapter']}")
            if view.get("status") in status_labels:
                parts.append(status_labels[view["status"]])
            if edge.get("assertion_kind"):
                parts.append(edge["assertion_kind"])
            label = " · ".join(parts).replace('"', "#quot;").replace("|", "#124;")
            lines.append(f'  {src} -->|"{label}"| {tgt}')

    mermaid_text = "\n".join(lines)

    if output_path:
        try:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(mermaid_text)
        except OSError:
            pass

    return mermaid_text


# =========================================================
# 影响分析
# =========================================================

def impact_analysis(
    book_root: Path,
    node_label: Optional[str] = None,
    chapter: Optional[int] = None,
) -> Dict[str, Any]:
    """Read-only review scope, not a proof that downstream prose must change.

    Definite = selected entity/current source mentions and the supplied source
    chapter. Possible = up to two graph hops and entity-index chapter references,
    including legacy, stale or unconfirmed evidence. Never edit prose or graph.
    """
    graph = load_json(book_root / "追踪" / GRAPH_FILE, {}) or {}
    if not graph and chapter is None:
        return {"ok": False, "error": "图谱不存在，请先 build"}
    if node_label is None and chapter is None:
        return {"ok": False, "error": "请提供节点标签或 --chapter"}
    nodes = {n["id"]: n for n in graph.get("nodes", [])}
    matched = [n for n in nodes.values() if node_label and node_label.lower() in n["label"].lower()]
    definite = {n["label"] for n in matched}
    seed_ids = {n["id"] for n in matched}
    possible = set()
    possible_chapters = set()
    references = []
    source_info = None
    if chapter is not None:
        chapter_file = find_chapter_file(book_root, chapter)
        if chapter_file is None:
            return {"ok": False, "error": "章节文件不存在", "chapter": chapter, "read_only": True}
        text = chapter_file.read_text(encoding="utf-8")
        known = _extraction_nodes(book_root)
        mentions = _known_mentions(text, [n["label"] for n in known])
        if node_label:
            mentions = [m for m in mentions if node_label.lower() in m[0].lower()]
        definite = {m[0] for m in mentions}
        source_info = {"chapter": chapter, "source_path": chapter_file.relative_to(book_root).as_posix(),
                       "source_hash": _text_hash(text)}
        for mention in mentions:
            references.append({"kind": "source_mention", "entity": mention[0],
                               "span": list(mention.span()), **source_info})
        seed_ids.update(nid for nid, node in nodes.items() if node["label"] in definite)
        # Removed/renamed mentions can remain in old graph evidence. Include them
        # as possible review targets, never as current source facts.
        for edge in graph.get("edges", []):
            evidence = edge.get("evidence") or {}
            if evidence.get("chapter", edge.get("chapter")) == chapter:
                if not node_label or edge["source"] in seed_ids or edge["target"] in seed_ids:
                    seed_ids.update((edge["source"], edge["target"]))
    direct, indirect = [], []
    seen_ids = set(seed_ids)
    frontier = set(seed_ids)
    seen_edges = set()
    source_cache = {}
    for depth in range(2):
        next_frontier = set()
        for index, edge in enumerate(graph.get("edges", [])):
            if edge["source"] not in frontier and edge["target"] not in frontier:
                continue
            next_frontier.update((edge["source"], edge["target"]))
            if index in seen_edges:
                continue
            seen_edges.add(index)
            view = _edge_view(edge, book_root, source_cache)
            item = {"from": edge["source"], "to": edge["target"],
                    "relation": edge.get("label", edge.get("type")), "chapter": edge.get("chapter"),
                    "status": view["status"], "semantic_review_required": view["semantic_review_required"]}
            (direct if depth == 0 else indirect).append(item)
            references.append({"kind": "graph_edge", **item,
                               "evidence": edge.get("evidence"), "evidence_status": view.get("evidence_status")})
            if isinstance(edge.get("chapter"), int):
                possible_chapters.add(edge["chapter"])
        frontier = next_frontier - seen_ids
        seen_ids.update(next_frontier)
    possible.update(nodes[nid]["label"] for nid in seen_ids if nid in nodes)
    labels = definite | possible
    index = load_json(book_root / "追踪" / ENTITY_INDEX_FILE, {}) or {}
    entities = index.get("entities", index) if isinstance(index, dict) else {}
    for label, info in entities.items():
        # Flat indexes may keep the type prefix from the summary template.
        name = label.split(":", 1)[-1].strip()
        if name not in labels:
            continue
        chapters = info.get("chapters", []) if isinstance(info, dict) else info
        if not isinstance(chapters, list):
            continue
        chapters = [number for number in chapters if isinstance(number, int)]
        possible_chapters.update(chapters)
        references.append({"kind": "entity_index", "entity": name, "chapters": chapters,
                           "source_path": f"追踪/{ENTITY_INDEX_FILE}", "status": "unverified_reference"})
    definite_chapters = {chapter} if chapter is not None else set()
    return {"ok": True, "node": node_label, "chapter": chapter,
            "matched": [{"id": n["id"], "label": n["label"], "type": n["type"]} for n in matched],
            "direct_impact": direct, "indirect_impact": indirect,
            "total_impact": len(direct) + len(indirect),
            "definite_entities": sorted(definite), "possible_entities": sorted(possible - definite),
            "definite_chapters": sorted(definite_chapters),
            "possible_chapters": sorted(possible_chapters - definite_chapters),
            "source": source_info, "references": references,
            "read_only": True, "semantic_review_required": True,
            "scope_note": "确定项仅表示修改源或当前原文点名；可能项来自两跳图谱及未核验索引，需逐章复核，不代表必须改文。"}
