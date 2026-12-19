#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""context_manager.py — 长篇上下文管理器 v1.1（纯标准库，无第三方依赖）。

解决百万字长篇写作中的"上下文爆炸"问题。不是把所有文件塞进上下文，
而是智能选取"不知道就会写错"的最小信息集。

纯标准库实现，集成本 skill 的四目录文件系统。

核心功能：
  1. compress — 压缩章节摘要（多章合并为回顾段）
  2. select — 为指定章节选取最小必读上下文（v1.1: 支持动态阶段）
  3. budget — 上下文预算管理（字数上限分配）
  4. report — 生成上下文使用报告
  5. stage — 查看当前章节所处阶段与预算策略（v1.1 新增）

v1.1 新增：动态上下文窗口
  - 根据全书进度（开篇/发展/深水/收束）自动切换预算比例
  - 收束阶段自动加载终局储备（里程碑组件）
  - 新增 stage 子命令，查看阶段判定与策略说明

数据来源：书籍工程的 追踪/、设定/、大纲/ 目录。
输出：结构化的上下文包（Markdown 格式，可直接注入写作提示）。

用法：
  python3 scripts/context_manager.py select "{书名目录}" --chapter 37
  python3 scripts/context_manager.py compress "{书名目录}" --from 1 --to 20
  python3 scripts/context_manager.py budget "{书名目录}" --chapter 37 --max-chars 8000
  python3 scripts/context_manager.py stage "{书名目录}" --chapter 37
"""

import argparse
import json
import sys
from pathlib import Path

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from context_pkg import (  # noqa: E402,F401
    BUDGET_RATIOS,
    COMPRESS_THRESHOLD,
    CONTEXT_STAGES,
    DEFAULT_MAX_CHARS,
    DEFAULT_MAX_CONTEXT_CHARS,
    DEFAULT_RECENT_CHAPTERS,
    STAGE_LABELS,
    STAGE_STRATEGIES,
    TIMELINE_RECENT_CHAPTERS,
    VERSION,
    _CARD_FIELDS,
    _ContextReader,
    _FALLBACK_CONTEXT_STAGES,
    _TIMELINE_EMPTY_CELLS,
    _TIMELINE_ROW_RE,
    _TIMELINE_SETTLED_RE,
    _estimate_total_chapters,
    _has_character_state,
    _has_state_value,
    _is_link_path,
    _package_sha256,
    _render_brief_context,
    _required_context,
    _safe_source_path,
    _select_character_card,
    _select_context_unlocked,
    _select_timeline_rows,
    _summary_is_reliable,
    _tracking_selection,
    _transaction_blocked_context,
    compress_summaries,
    count_chars,
    determine_stage,
    extract_active_foreshadows,
    extract_mentioned_characters,
    extract_milestone_content,
    extract_relevant_timeline,
    find_book_dir,
    generate_brief_context,
    generate_context_report,
    get_dynamic_budget_ratios,
    get_recent_summaries,
    inspect_tracking_state,
    parse_chapter_summaries,
    read_file_safe,
    select_context,
    truncate_text,
    verify_context,
)


# =========================================================
# CLI
# =========================================================

def main():
    # Windows 中文控制台默认 GBK 输出，在 Git Bash 等 UTF-8 终端下会乱码；统一按 UTF-8 输出
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    parser = argparse.ArgumentParser(
        description="长篇上下文管理器 — 智能选取最小必读上下文",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")

    # select 命令
    p_select = sub.add_parser("select", help="为目标章节选取上下文")
    p_select.add_argument("book_dir", help="书籍工程目录")
    p_select.add_argument("--chapter", type=int, required=True, help="目标章节号")
    p_select.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS, help="上下文预算上限")
    p_select.add_argument("--brief", action="store_true", help="输出精简版（本节速记格式）")
    p_select.add_argument("--json", action="store_true", help="输出 JSON 格式")
    p_select.add_argument("--output", help="输出文件路径")
    p_select.add_argument("--stage", help="手动指定阶段（opening/development/deepwater/finale），默认自动判定")

    p_verify = sub.add_parser("verify", help="只读核验已有 JSON 上下文包及其来源")
    p_verify.add_argument("book_dir", help="书籍工程目录（不采用包内目录）")
    p_verify.add_argument("--context", required=True, help="待核验的 JSON 上下文包")

    p_inspect = sub.add_parser("inspect-state", help="只读检查追踪布局，生成工程外整理候选")
    p_inspect.add_argument("book_dir")
    p_inspect.add_argument("--chapter", type=int, required=True)
    p_inspect.add_argument("--output", help="工程外新建 JSON 文件；省略则只输出 JSON")

    # compress 命令
    p_compress = sub.add_parser("compress", help="压缩多章摘要为回顾段")
    p_compress.add_argument("book_dir", help="书籍工程目录")
    p_compress.add_argument("--from", dest="from_ch", type=int, required=True, help="起始章号")
    p_compress.add_argument("--to", dest="to_ch", type=int, required=True, help="结束章号")
    p_compress.add_argument("--output", help="输出文件路径")

    # budget 命令
    p_budget = sub.add_parser("budget", help="查看上下文预算分配")
    p_budget.add_argument("book_dir", help="书籍工程目录")
    p_budget.add_argument("--chapter", type=int, required=True, help="目标章节号")
    p_budget.add_argument("--max-chars", type=int, default=DEFAULT_MAX_CHARS, help="上下文预算上限")

    # stage 命令（v1.1 新增）
    p_stage = sub.add_parser("stage", help="查看当前章节所处阶段与预算策略")
    p_stage.add_argument("book_dir", help="书籍工程目录")
    p_stage.add_argument("--chapter", type=int, required=True, help="目标章节号")

    args = parser.parse_args()

    if args.command == "select":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            print(f"错误：未找到书籍工程目录 {args.book_dir}", file=sys.stderr)
            sys.exit(1)

        # v1.1: 支持手动指定阶段
        stage = args.stage if args.stage else None
        context = select_context(book_dir, args.chapter, args.max_chars, stage=stage)

        if args.json:
            output = json.dumps(context, ensure_ascii=False, indent=2)
        elif args.brief:
            output = generate_brief_context(context)
        else:
            output = generate_context_report(context)

        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
            print(f"上下文包已写入 {args.output}")
        else:
            print(output)
        if not context["ready"]:
            reasons = context.get("errors") or context.get("missing_required") or ["required_context_missing"]
            print("上下文包未就绪，不能用于写作：" + "；".join(str(r) for r in reasons), file=sys.stderr)
            if "transaction_incomplete" in reasons:
                print("本章事务尚未结束：select 须在 prepare 之前运行；"
                      "要更换来源请先 recover，改完后先 select 再重新 prepare。", file=sys.stderr)
            sys.exit(1)

    elif args.command == "inspect-state":
        try:
            book_dir = Path(args.book_dir).absolute()
            result = inspect_tracking_state(book_dir, args.chapter)
            output = json.dumps(result, ensure_ascii=False, indent=2)
            if args.output:
                target = Path(args.output).resolve()
                try:
                    target.relative_to(book_dir.resolve())
                except ValueError:
                    pass
                else:
                    raise ValueError("output_must_be_outside_book")
                with target.open("x", encoding="utf-8") as handle:
                    handle.write(output)
            print(output)
        except (OSError, ValueError, RuntimeError) as exc:
            print(json.dumps({"error": str(exc), "applied": False}, ensure_ascii=False), file=sys.stderr)
            sys.exit(1)

    elif args.command == "verify":
        try:
            packet = json.loads(Path(args.context).read_text(encoding="utf-8-sig"))
            result = verify_context(Path(args.book_dir), packet)
        except (OSError, ValueError, RecursionError):
            result = {"ready": False, "status": "malformed", "changed": [], "missing": [],
                      "errors": ["context_package_unreadable_or_invalid_json"]}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(0 if result["ready"] else 1)

    elif args.command == "compress":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            print(f"错误：未找到书籍工程目录", file=sys.stderr)
            sys.exit(1)

        all_summaries = parse_chapter_summaries(book_dir)
        result = compress_summaries(all_summaries, args.from_ch, args.to_ch)

        if args.output:
            Path(args.output).write_text(result, encoding="utf-8")
            print(f"压缩摘要已写入 {args.output}")
        else:
            print(result)

    elif args.command == "budget":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            print(f"错误：未找到书籍工程目录", file=sys.stderr)
            sys.exit(1)

        context = select_context(book_dir, args.chapter, args.max_chars)

        print(f"上下文预算分配（第{args.chapter}章，上限 {args.max_chars} 字符）")
        print(f"{'组件':<25} {'预算':>8} {'实际':>8} {'使用率':>8}")
        print("-" * 55)
        # v1.1: 使用实际使用的预算比例
        used_ratios = context.get("budget_ratios_used", BUDGET_RATIOS)
        for name, comp in context["components"].items():
            budget_pct = used_ratios.get(name, 0) * 100
            actual = comp.get("chars", 0)
            actual_pct = (actual / args.max_chars * 100) if args.max_chars > 0 else 0
            print(f"{name:<25} {budget_pct:>7.0f}% {actual:>8} {actual_pct:>7.1f}%")
        print("-" * 55)
        print(f"{'总计':<25} {'100%':>8} {context['total_chars']:>8} {context['budget_used']:>7.1f}%")

    elif args.command == "stage":
        book_dir = find_book_dir(args.book_dir)
        if not book_dir:
            print(f"错误：未找到书籍工程目录 {args.book_dir}", file=sys.stderr)
            sys.exit(1)

        stage = determine_stage(book_dir, args.chapter)
        stage_label = STAGE_LABELS.get(stage, stage)
        ratios = get_dynamic_budget_ratios(stage)
        total = _estimate_total_chapters(book_dir)

        print(f"阶段判定结果（第{args.chapter}章）")
        print(f"{'=' * 50}")
        print(f"  当前阶段：{stage_label} ({stage})")
        if total:
            progress = args.chapter / total * 100
            print(f"  全书进度：{args.chapter}/{total} 章 ({progress:.1f}%)")
        else:
            print(f"  全书进度：无法推算总章数（使用默认阶段）")
        print(f"{'=' * 50}")

        print(f"\n预算比例分配：")
        for name, ratio in sorted(ratios.items(), key=lambda x: -x[1]):
            print(f"  {name:<25} {ratio:>6.0%}")

        print(f"\n推荐策略：")
        print(f"  {STAGE_STRATEGIES.get(stage, '无策略说明。')}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
