#!/usr/bin/env python3
"""轻量知识图谱：节点+边+版本，支撑百万字级联影响分析。

职责：
1. 从 entity_index.json + 章节摘要 构建节点（角色/事件/地点/物品/势力）
2. 从已登记实体和关系描述提取带来源的候选，必须语义复核，不能自动确认正史
3. 改纲时级联标记受影响节点（cascade_pending）
4. 导出 Mermaid 可视化（可选）
5. 版本管理（每次更新写入时间戳，旧版保留备份）

数据落在 `追踪/story_graph.json`。
纯标准库，无第三方依赖。
"""


import argparse
import hashlib
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from common import (atomic_write_json, canonical_read_lock, extract_summary_fields,
                    find_chapter_file, load_char_names)
from story_graph_pkg import (  # noqa: E402,F401
    CHAPTER_SUMMARY_FILE,
    CHARACTER_STATE_FILE,
    EDGE_TYPES,
    ENTITY_INDEX_FILE,
    EXTRACTOR,
    GRAPH_FILE,
    NODE_TYPES,
    RELATION_PATTERNS,
    STRUCTURAL_EDGE_TYPES,
    VERSION,
    _MODIFIERS,
    _edge_view,
    _endpoint_boundary,
    _graph_edges,
    _known_mentions,
    _quote_ranges,
    _relation_candidates,
    _replace_source_edges,
    _text_hash,
    backup_graph,
    ensure_dir,
    load_json,
    read_text,
    save_json,
    _entity_nodes,
    _extract_edges_from_summaries,
    _extract_from_chapter_unlocked,
    _extract_from_summaries,
    _extraction_nodes,
    _refresh_stats,
    _store_nodes,
    _summary_chapter_blocks,
    extract_and_update,
    extract_character_nodes,
    extract_entity_nodes,
    extract_from_chapter,
    _build_graph_unlocked,
    _update_chapter_unlocked,
    build_graph,
    cascade_mark,
    update_chapter,
    export_mermaid,
    impact_analysis,
    query_graph,
)

def main():
    # Windows 中文控制台默认 GBK 输出，在 Git Bash 等 UTF-8 终端下会乱码；统一按 UTF-8 输出
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    parser = argparse.ArgumentParser(
        description="轻量知识图谱：节点+边+版本，支撑百万字级联影响分析",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python scripts/story_graph.py build "{书名目录}"
  python scripts/story_graph.py query "{书名目录}" 林雷
  python scripts/story_graph.py query "{书名目录}" 林雷 --depth 2
  python scripts/story_graph.py cascade "{书名目录}" --from-chapter 50 --desc "改主线"
  python scripts/story_graph.py impact "{书名目录}" 林雷
  python scripts/story_graph.py impact "{书名目录}" --chapter 37
  python scripts/story_graph.py export "{书名目录}" --output graph.md
  python scripts/story_graph.py status "{书名目录}"
  python scripts/story_graph.py update "{书名目录}" --chapter 37
        """,
    )
    sub = parser.add_subparsers(dest="command")

    p_build = sub.add_parser("build", help="构建/更新知识图谱")
    p_build.add_argument("book_root", help="书籍工程根目录")
    p_build.add_argument("--from-scratch", action="store_true", help="从头重建")

    p_query = sub.add_parser("query", help="查询节点及邻接关系")
    p_query.add_argument("book_root", help="书籍工程根目录")
    p_query.add_argument("node", help="节点标签（模糊匹配）")
    p_query.add_argument("--depth", type=int, default=1, help="查询深度（默认1）")

    p_cascade = sub.add_parser("cascade", help="改纲后标记受影响节点")
    p_cascade.add_argument("book_root", help="书籍工程根目录")
    p_cascade.add_argument("--from-chapter", type=int, required=True, help="改纲影响起始章节")
    p_cascade.add_argument("--desc", default="", help="改纲说明")

    p_impact = sub.add_parser("impact", help="只读列出修改源及可能需要复核的关联实体/章节")
    p_impact.add_argument("book_root", help="书籍工程根目录")
    p_impact.add_argument("node", nargs="?", help="节点标签（可选）")
    p_impact.add_argument("--chapter", type=int, help="修改源章号；只读列出确定/可能复核范围")

    p_export = sub.add_parser("export", help="导出 Mermaid 可视化")
    p_export.add_argument("book_root", help="书籍工程根目录")
    p_export.add_argument("--output", help="输出文件路径")

    p_status = sub.add_parser("status", help="查看图谱状态")
    p_status.add_argument("book_root", help="书籍工程根目录")

    p_update = sub.add_parser("update", help="增量更新单章（每章写完后调用）")
    p_update.add_argument("book_root", help="书籍工程根目录")
    p_update.add_argument("--chapter", type=int, required=True, help="章节号")

    # v1.1 新增 extract 子命令
    p_extract = sub.add_parser("extract", help="从正文章节提取实体和关系候选（需语义复核）")
    p_extract.add_argument("book_root", help="书籍工程根目录")
    p_extract.add_argument("--chapter", type=int, required=True, help="章节号")
    p_extract.add_argument("--update", action="store_true", help="提取后自动更新图谱")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(2)

    book_root = Path(args.book_root).expanduser().resolve()

    if args.command == "build":
        graph = build_graph(book_root, from_scratch=args.from_scratch)
        graph_path = book_root / "追踪" / GRAPH_FILE
        save_json(graph_path, graph)
        print(json.dumps({
            "ok": True,
            "stats": graph["stats"],
            "saved_to": str(graph_path),
        }, ensure_ascii=False, indent=2))

    elif args.command == "query":
        result = query_graph(book_root, args.node, args.depth)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.command == "cascade":
        result = cascade_mark(book_root, args.from_chapter, args.desc)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.command == "impact":
        result = impact_analysis(book_root, args.node, args.chapter)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.command == "export":
        out = Path(args.output) if args.output else None
        text = export_mermaid(book_root, out)
        if not args.output:
            print(text)

    elif args.command == "status":
        graph_path = book_root / "追踪" / GRAPH_FILE
        graph = load_json(graph_path)
        if not graph:
            print(json.dumps({"ok": False, "error": "图谱不存在"}, ensure_ascii=False))
            sys.exit(1)
        cascade = graph.get("cascade", {})
        print(json.dumps({
            "ok": True,
            "stats": graph["stats"],
            "updated_at": graph.get("updated_at"),
            "cascade": cascade,
            "has_pending_cascade": any(
                n.get("cascade_pending") for n in graph.get("nodes", [])
            ),
        }, ensure_ascii=False, indent=2))

    elif args.command == "update":
        result = update_chapter(book_root, args.chapter)
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.command == "extract":
        if args.update:
            result = extract_and_update(book_root, args.chapter)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            result = extract_from_chapter(book_root, args.chapter)
            print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
