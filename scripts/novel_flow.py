#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""novel_flow.py — 统一流程执行器 v1.1（纯标准库，无第三方依赖）。

将本 skill 的分散工作流（开书/写章/日更/检修/改纲）整合为统一入口，
提供可脚本化的流程编排。纯标准库实现，编排的是本 skill 的现有脚本生态。

核心命令：
  status   — 诊断书籍工程状态（会话恢复+欠账检查+下一步建议）
  prepare  — 写前准备（大纲锚点注入+上下文选取+节奏预检）
  write    — 单章写作流程编排（prepare→[Agent写]→check→track）
  daily    — 日更批量模式（串行执行N章 write）
  revise   — 改纲级联（锚点重算+图谱标记+索引重建）
  report   — 进度报告（全书进度+追踪状态+质量趋势）
  rollback — 从指定快照恢复追踪文件
  unlock   — 强制清除执行锁
  snapshots — 列出可用快照

不是替代 Agent 的创作功能，而是编排 Agent 的工作流——
Agent 负责"写"，本脚本负责"前后脚的确定性问题"。

用法：
  python3 scripts/novel_flow.py status "{书名目录}"
  python3 scripts/novel_flow.py prepare "{书名目录}" --chapter 37
  python3 scripts/novel_flow.py daily "{书名目录}" --chapters 3
  python3 scripts/novel_flow.py report "{书名目录}"
  python3 scripts/novel_flow.py rollback "{书名目录}" --snapshot {timestamp}
  python3 scripts/novel_flow.py unlock "{书名目录}"
  python3 scripts/novel_flow.py snapshots "{书名目录}"
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from novel_flow_pkg import (  # noqa: E402,F401
    DEFAULT_MAX_CHARS,
    DEFAULT_MIN_CHARS,
    FLOW_LOCK_FILE,
    FLOW_SCRIPT_TIMEOUT,
    FLOW_SNAPSHOT_DIR,
    FLOW_SNAPSHOT_MAX_KEEP,
    SCRIPTS_DIR,
    SNAPSHOT_TRACKING_FILES,
    VERSION,
    _acquire_lock_inner,
    _cleanup_old_snapshots,
    _cmd_check_inner,
    _cmd_prepare_inner,
    _cmd_track_inner,
    _create_snapshot_locked,
    _find_chapter_file,
    _is_explicit_zero_match,
    _is_pid_alive,
    _lock_is_expired,
    _lock_path,
    _prepare_query_and_entity,
    _recover_interrupted_snapshot_restore,
    _restore_journal_path,
    _restore_private_child,
    _skipped_prepare_step,
    _snapshot_dir,
    _snapshot_manifest,
    _write_restore_journal,
    acquire_lock,
    check_foreshadow_overdue,
    check_gate_passed,
    check_tracking_sync,
    cmd_check,
    cmd_daily,
    cmd_prepare,
    cmd_report,
    cmd_status,
    cmd_track,
    cmd_write,
    create_snapshot,
    find_book_dir,
    find_latest_chapter,
    find_next_chapter_outline,
    force_unlock,
    list_snapshots,
    read_file_safe,
    release_lock,
    restore_snapshot,
    run_script,
)


def main():
    # Windows 中文控制台默认 GBK 输出，在 Git Bash 等 UTF-8 终端下会乱码；统一按 UTF-8 输出
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    parser = argparse.ArgumentParser(
        description="统一流程执行器 — 编排写作工作流（v1.1 幂等回滚）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")

    # status
    p_status = sub.add_parser("status", help="诊断书籍工程状态")
    p_status.add_argument("book_dir", help="书籍工程目录")
    p_status.add_argument("--json", action="store_true")

    # prepare
    p_prepare = sub.add_parser("prepare", help="写前准备")
    p_prepare.add_argument("book_dir", help="书籍工程目录")
    p_prepare.add_argument("--chapter", type=int, required=True)
    p_prepare.add_argument("--quota", choices=["A", "B", "C"], help="A/B/C配额预声明")
    p_prepare.add_argument("--json", action="store_true")

    # check
    p_check = sub.add_parser("check", help="写后检查")
    p_check.add_argument("book_dir", help="书籍工程目录")
    p_check.add_argument("--chapter", type=int, required=True)
    p_check.add_argument("--file", required=True, help="章节文件路径")
    p_check.add_argument("--json", action="store_true")

    # track
    p_track = sub.add_parser("track", help="追踪更新")
    p_track.add_argument("book_dir", help="书籍工程目录")
    p_track.add_argument("--chapter", type=int, required=True)
    p_track.add_argument("--json", action="store_true")

    # daily
    p_daily = sub.add_parser("daily", help="日更批量模式")
    p_daily.add_argument("book_dir", help="书籍工程目录")
    p_daily.add_argument("--chapters", type=int, default=3, help="目标章数")
    p_daily.add_argument("--json", action="store_true")

    # write
    p_write = sub.add_parser("write", help="单章写作流程编排（prepare→check→track）")
    p_write.add_argument("book_dir", help="书籍工程目录")
    p_write.add_argument("--chapter", type=int, required=True)
    p_write.add_argument("--quota", choices=["A", "B", "C"], help="A/B/C配额预声明")
    p_write.add_argument("--json", action="store_true")

    # report
    p_report = sub.add_parser("report", help="进度报告")
    p_report.add_argument("book_dir", help="书籍工程目录")
    p_report.add_argument("--output", help="输出文件路径")

    # revise
    p_revise = sub.add_parser("revise", help="改纲级联")
    p_revise.add_argument("book_dir", help="书籍工程目录")
    p_revise.add_argument("--from-chapter", type=int, required=True)
    p_revise.add_argument("--description", default="")
    p_revise.add_argument("--json", action="store_true")

    # rollback
    p_rollback = sub.add_parser("rollback", help="从指定快照恢复追踪文件")
    p_rollback.add_argument("book_dir", help="书籍工程目录")
    p_rollback.add_argument("--snapshot", required=True,
                             help="快照时间戳（格式: YYYYMMDD_HHMMSS）")

    # unlock
    p_unlock = sub.add_parser("unlock", help="强制清除执行锁")
    p_unlock.add_argument("book_dir", help="书籍工程目录")

    # snapshots
    p_snapshots = sub.add_parser("snapshots", help="列出可用快照")
    p_snapshots.add_argument("book_dir", help="书籍工程目录")

    args = parser.parse_args()

    if args.command == "status":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            print(f"错误：未找到书籍工程", file=sys.stderr)
            sys.exit(1)
        result = cmd_status(book_dir, args)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"=== 书籍工程状态 ===")
            print(f"最新章节：第{result['latest_chapter']}章")
            print(f"下一章纲：第{result.get('next_chapter_with_outline', '?')}章")
            print(f"门禁状态：{'✅' if result['checks'].get('latest_gate_passed') else '❌'}")
            print(f"超期伏笔：{result['checks'].get('overdue_foreshadows', 0)} 条")
            for rec in result["recommendations"]:
                print(rec)

    elif args.command == "prepare":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            print(f"错误：未找到书籍工程", file=sys.stderr)
            sys.exit(1)
        result = cmd_prepare(book_dir, args.chapter, args)
        if result.get("error"):
            print(f"错误：{result['error']}", file=sys.stderr)
            sys.exit(1)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"=== 写前准备 — 第{args.chapter}章 ===")
            for step in result["steps"]:
                status = "✅" if step["success"] else "❌"
                print(f"{status} {step['name']}")
                if step.get("output"):
                    output = step["output"] if step["name"] == "context_select" else step["output"][:200]
                    print(f"   {output}")
            print(f"\n{'✅ 准备就绪' if result['all_ready'] else '❌ 准备失败'}")
        if not result["all_ready"]:
            sys.exit(1)

    elif args.command == "check":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            sys.exit(1)
        result = cmd_check(book_dir, args.chapter, args.file)
        if result.get("error"):
            print(f"错误：{result['error']}", file=sys.stderr)
            sys.exit(1)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            for step in result["steps"]:
                status = "✅" if step["success"] else "❌"
                print(f"{status} {step['name']}")

    elif args.command == "track":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            sys.exit(1)
        result = cmd_track(book_dir, args.chapter)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            for step in result["steps"]:
                status = "✅" if step["success"] else "❌"
                print(f"{status} {step['name']}")

    elif args.command == "write":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            print(f"错误：未找到书籍工程", file=sys.stderr)
            sys.exit(1)
        result = cmd_write(book_dir, args.chapter, args)
        if result.get("error"):
            print(f"错误：{result['error']}", file=sys.stderr)
            sys.exit(1)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"=== 单章写作 — 第{args.chapter}章 ===")
            print(f"准备：{'✅' if result.get('prepare_ready') else '❌'}")
            if result["status"] == "check_failed":
                print(f"检查：❌")
            elif result.get("check_passed"):
                print(f"检查：✅")
            else:
                print(f"检查：—")
            if result.get("track_done"):
                print(f"追踪：✅")
            print(f"状态：{result['status']}")
            if result.get("message"):
                print(result["message"])

    elif args.command == "daily":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            sys.exit(1)
        result = cmd_daily(book_dir, args.chapters)
        if result.get("error"):
            print(f"错误：{result['error']}", file=sys.stderr)
            sys.exit(1)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"=== 日更模式 — 目标 {args.chapters} 章 ===")
            if result.get("snapshot"):
                print(f"快照备份：snapshot_{result['snapshot']}")
            print(f"完成：{result['completed']} | 失败：{result['failed']}")
            for ch in result["chapters"]:
                print(f"  第{ch['chapter']}章：{ch['status']}")

    elif args.command == "report":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            sys.exit(1)
        report = cmd_report(book_dir)
        if args.output:
            Path(args.output).write_text(report, encoding="utf-8")
            print(f"报告已写入 {args.output}")
        else:
            print(report)

    elif args.command == "revise":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            sys.exit(1)
        # 改纲级联：锚点重算
        rc, stdout, stderr = run_script(
            "outline_anchor.py",
            ["init", str(book_dir), "--from-chapter", str(args.from_chapter)],
            book_dir
        )
        print(f"锚点重算：{'✅' if rc == 0 else '❌'}")
        if stdout:
            print(stdout[:300])
        # 图谱级联标记
        rc2, stdout2, stderr2 = run_script(
            "story_graph.py",
            ["cascade", str(book_dir), "--from-chapter", str(args.from_chapter)],
            book_dir
        )
        print(f"图谱级联：{'✅' if rc2 == 0 else '❌'}")
        if stdout2:
            print(stdout2[:300])
        # 实体索引重建
        rc3, stdout3, stderr3 = run_script(
            "entity_index.py",
            ["build", str(book_dir)],
            book_dir
        )
        print(f"索引重建：{'✅' if rc3 == 0 else '❌'}")

    elif args.command == "rollback":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            print(f"错误：未找到书籍工程", file=sys.stderr)
            sys.exit(1)
        ok, msg = restore_snapshot(book_dir, args.snapshot)
        if ok:
            print(f"回滚成功：{msg}")
        else:
            print(f"回滚失败：{msg}", file=sys.stderr)
            sys.exit(1)

    elif args.command == "unlock":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            print(f"错误：未找到书籍工程", file=sys.stderr)
            sys.exit(1)
        ok, msg = force_unlock(book_dir)
        print(msg)

    elif args.command == "snapshots":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            print(f"错误：未找到书籍工程", file=sys.stderr)
            sys.exit(1)
        snapshots = list_snapshots(book_dir)
        if not snapshots:
            print("当前无可用快照。")
        else:
            print(f"可用快照（共 {len(snapshots)} 个，保留上限 {FLOW_SNAPSHOT_MAX_KEEP}）:")
            for snap in snapshots:
                print(f"  snapshot_{snap['timestamp']}  —  {snap['file_count']} 个文件: {', '.join(snap['files'])}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
