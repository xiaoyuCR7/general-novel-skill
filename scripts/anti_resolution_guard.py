#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""anti_resolution_guard.py — 反速决守卫 v1.0（纯标准库，无第三方依赖）。

检测 AI 写作中的"快速解决"倾向，强制留钩子，防止剧情透支。
规则依据 references/craft/reverse-brake.md 反向刹车理论。

核心功能：
  1. 速决模式检测（6 种）：冲突速决 / 秘密速揭 / 悬念速解 /
     危机速过 / 关系速定 / 成长速升
  2. 冷却期机制：从章节摘要 + 伏笔台账检测冷却期违规
  3. 钩子充足度检查：每章至少 1 个未解钩子，强度分级
  4. 问题增量检查：结尾未解问题数 >= 开头（终局卷除外

CLI 子命令：
  check     — 检查单章速决问题
  cooling   — 检查冷却期违规
  hooks     — 检查钩子充足度
  report    — 全书速决趋势报告

数据结构 ResolutionIssue：
  {
    "type": "conflict|secret|suspense|crisis|relationship|growth",
    "severity": "blocking|warn",
    "location": "开头/中间/结尾",
    "description": "...",
    "suggestion": "..."
  }

退出码：0 = 通过；1 = 有 blocking 问题；2 = 参数/文件错误。
"""


import argparse
import json
import os
import re
import sys
from pathlib import Path

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from anti_resolution_pkg import (  # noqa: E402,F401
    CHAPTER_NUM_RE,
    CONFLICT_RESOLVE_MARKERS,
    CONFLICT_SETUP_MARKERS,
    CRISIS_RESOLVE_MARKERS,
    CRISIS_SETUP_MARKERS,
    FORESHADOW_RESOLVED,
    FORESHADOW_STATUS_UNRESOLVED,
    GROWTH_TRIGGER_MARKERS,
    HOOK_WINDOW_CHARS,
    MEDIUM_HOOK_PATTERNS,
    MINI_FORESHADOW_MAX_STARS,
    QUICK_RESOLUTION_PARA_WINDOW,
    QUICK_RESOLUTION_WINDOW,
    QUOTE_RE,
    QUESTION_RESOLVE_MARKERS,
    QUESTION_SETUP_MARKERS,
    RELATIONSHIP_RESOLVE_MARKERS,
    RELATIONSHIP_SETUP_MARKERS,
    SECRET_REVEAL_MARKERS,
    SECRET_SETUP_MARKERS,
    STRONG_HOOK_PATTERNS,
    SUSPENSE_RESOLVE_MARKERS,
    SUSPENSE_SETUP_MARKERS,
    TYPE_LABELS,
    WEAK_HOOK_PATTERNS,
    _ensure_utf8,
    _find_marker_positions,
    _read_file,
    count_chars_nonws,
    extract_chapter_number,
    get_location,
    split_paragraphs,
    strip_dialogue,
    _detect_quick_resolution,
    detect_all_resolutions,
    detect_conflict_resolution,
    detect_crisis_passed,
    detect_growth_spike,
    detect_relationship_settled,
    detect_secret_reveal,
    detect_suspense_resolve,
    check_hook_sufficiency,
    check_question_delta,
    count_questions,
    detect_hooks,
    get_end_window,
    hook_strength_level,
    check_conflict_cooldown,
    check_foreshadow_cooldown,
    check_new_character_reveal,
    parse_chapter_summaries,
    parse_foreshadow_ledger,
    check_volume_pacing_quota,
    generate_book_report,
    print_book_report,
    print_check_report,
    print_cooling_report,
    run_chapter_check,
    scan_book_directory,
)

def main():
    _ensure_utf8()

    parser = argparse.ArgumentParser(
        description="反速决守卫 v1.0：检测 AI 写作中的快速解决倾向，强制留钩子"
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # check 子命令
    p_check = subparsers.add_parser("check", help="检查单章速决问题")
    p_check.add_argument("chapter_file", help="章节文件路径")
    p_check.add_argument("--json", action="store_true", help="输出 JSON 格式结果")
    p_check.add_argument("--fix-hints", action="store_true", help="输出修复建议")
    p_check.add_argument("--no-hooks", action="store_true", help="跳过钩子检查")
    p_check.add_argument("--no-delta", action="store_true", help="跳过问题增量检查")
    p_check.add_argument("--final-volume", action="store_true", help="终局卷（豁免问题增量递减）")

    # cooling 子命令
    p_cool = subparsers.add_parser("cooling", help="检查冷却期违规")
    p_cool.add_argument("book_dir", help="书籍目录路径")
    p_cool.add_argument("--chapter", type=int, default=0, help="当前章号（默认从最新章节推断）")
    p_cool.add_argument("--json", action="store_true", help="输出 JSON 格式结果")
    p_cool.add_argument("--fix-hints", action="store_true", help="输出修复建议")

    # hooks 子命令
    p_hooks = subparsers.add_parser("hooks", help="检查钩子充足度")
    p_hooks.add_argument("chapter_file", help="章节文件路径")
    p_hooks.add_argument("--json", action="store_true", help="输出 JSON 格式结果")

    pacing_p = subparsers.add_parser(
        "pacing", help="校验卷级快/中/慢节奏配额锁"
    )
    pacing_p.add_argument("history_json", help="节奏历史 JSON 文件路径（列表或含 tiers 键的对象）")
    pacing_p.add_argument("--max-fast", type=int, default=3, help="单卷快档上限（默认 3）")
    pacing_p.add_argument("--max-consecutive-fast", type=int, default=1, help="连续快档上限（默认 1）")
    pacing_p.add_argument("--min-slow-ratio", type=float, default=0.15, help="慢档占比下限（默认 0.15）")
    pacing_p.add_argument("--json", action="store_true", help="JSON 输出")

        # report 子命令
    p_report = subparsers.add_parser("report", help="全书速决趋势报告")
    p_report.add_argument("book_dir", help="书籍目录路径")
    p_report.add_argument("--json", action="store_true", help="输出 JSON 格式结果")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 2

    # ---- check ----
    if args.command == "check":
        text = _read_file(args.chapter_file)
        if not text:
            print(f"错误：无法读取章节文件 {args.chapter_file}", file=sys.stderr)
            return 2

        chap_num = extract_chapter_number(args.chapter_file)
        result = run_chapter_check(
            text,
            check_hooks=not args.no_hooks,
            check_delta=not args.no_delta,
            is_final_volume=args.final_volume,
        )

        if args.json:
            # 清理不可序列化字段
            clean = dict(result)
            print(json.dumps(clean, ensure_ascii=False, indent=2))
        else:
            print_check_report(result, chap_num, show_fix_hints=args.fix_hints)

        return 0 if result["passed"] else 1

    # ---- cooling ----
    elif args.command == "cooling":
        book_dir = args.book_dir
        if not os.path.isdir(book_dir):
            print(f"错误：书籍目录不存在 {book_dir}", file=sys.stderr)
            return 2

        # 读取伏笔台账
        ledger_path = os.path.join(book_dir, "追踪", "伏笔台账.md")
        foreshadow_violations = []
        if os.path.isfile(ledger_path):
            ledger_text = _read_file(ledger_path)
            foreshadows = parse_foreshadow_ledger(ledger_text)
            foreshadow_violations = check_foreshadow_cooldown(
                foreshadows, args.chapter or 999
            )
        else:
            print("提示：未找到伏笔台账（追踪/伏笔台账.md），跳过伏笔冷却检查", file=sys.stderr)

        # 读取章节摘要
        summary_path = os.path.join(book_dir, "追踪", "章节摘要.md")
        conflict_violations = []
        current_chap = args.chapter
        if os.path.isfile(summary_path):
            summary_text = _read_file(summary_path)
            chapters = parse_chapter_summaries(summary_text)
            if not current_chap and chapters:
                current_chap = max(ch["chapter"] for ch in chapters)
            if current_chap:
                conflict_violations = check_conflict_cooldown(chapters, current_chap)
        else:
            print("提示：未找到章节摘要（追踪/章节摘要.md），跳过冲突冷却检查", file=sys.stderr)

        # 新角色背景速揭（从最新章节文件检测）
        char_violations = []
        chap_files = scan_book_directory(book_dir)
        if chap_files and current_chap:
            for cn, cp in chap_files:
                if cn == current_chap:
                    text = _read_file(cp)
                    char_violations = check_new_character_reveal(text)
                    break

        if args.json:
            output = {
                "foreshadow_violations": foreshadow_violations,
                "conflict_violations": conflict_violations,
                "character_violations": char_violations,
                "total_blocking": (
                    sum(1 for v in foreshadow_violations if v["severity"] == "blocking")
                    + sum(1 for v in conflict_violations if v["severity"] == "blocking")
                    + sum(1 for v in char_violations if v["severity"] == "blocking")
                ),
            }
            print(json.dumps(output, ensure_ascii=False, indent=2))
        else:
            print_cooling_report(foreshadow_violations, conflict_violations, char_violations)

        total_blocking = (
            sum(1 for v in foreshadow_violations if v["severity"] == "blocking")
            + sum(1 for v in conflict_violations if v["severity"] == "blocking")
            + sum(1 for v in char_violations if v["severity"] == "blocking")
        )
        return 0 if total_blocking == 0 else 1

    # ---- hooks ----
    elif args.command == "hooks":
        text = _read_file(args.chapter_file)
        if not text:
            print(f"错误：无法读取章节文件 {args.chapter_file}", file=sys.stderr)
            return 2

        hooks = detect_hooks(text)
        strength = hook_strength_level(hooks)
        has_hook, _, hook_issues, _ = check_hook_sufficiency(text)

        if args.json:
            output = {
                "has_hook": has_hook,
                "strength": strength,
                "hooks": hooks,
                "issues": hook_issues,
            }
            print(json.dumps(output, ensure_ascii=False, indent=2))
        else:
            sep = "=" * 16
            print(f"\n{sep} 钩子充足度检查 {sep}")
            print(f"\n  最强钩子等级：{strength}")
            all_hooks = hooks["strong"] + hooks["medium"] + hooks["weak"]
            print(f"  钩子总数：{len(all_hooks)}")
            if all_hooks:
                print("\n  检测到的钩子：")
                for h in all_hooks:
                    print(f"    [{h['strength']}] {h['pattern']}：{h['match']}")
            if hook_issues:
                print("\n  问题：")
                for issue in hook_issues:
                    print(f"    [{issue['severity']}] {issue['description']}")
            print(f"\n  结论：{'PASS' if has_hook else 'FAIL'}")

        return 0 if has_hook else 1

    # ---- report ----
    elif args.command == "report":
        book_dir = args.book_dir
        if not os.path.isdir(book_dir):
            print(f"错误：书籍目录不存在 {book_dir}", file=sys.stderr)
            return 2

        report = generate_book_report(book_dir)

        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
        else:
            print_book_report(report)

        return 0 if report.get("passed", False) else 1

    # ---- pacing ----
    elif args.command == "pacing":
        hp = args.history_json
        if not os.path.isfile(hp):
            print(f"错误：节奏历史文件不存在 {hp}", file=sys.stderr)
            return 2
        with open(hp, "r", encoding="utf-8-sig") as f:
            raw = json.load(f)
        if isinstance(raw, list):
            history = raw
        elif isinstance(raw, dict) and isinstance(raw.get("tiers"), list):
            history = raw["tiers"]
        else:
            print("错误：节奏历史文件须为 JSON 数组，或包含列表字段 'tiers' 的 JSON 对象", file=sys.stderr)
            return 2
        passed, violations, summary = check_volume_pacing_quota(
            history,
            max_fast_per_volume=args.max_fast,
            max_consecutive_fast=args.max_consecutive_fast,
            min_slow_ratio=args.min_slow_ratio,
        )
        if args.json:
            print(json.dumps({"passed": passed, "summary": summary, "violations": violations}, ensure_ascii=False, indent=2))
        else:
            print(f"卷级节奏校验：{'PASS' if passed else 'FAIL'} | {summary['counts']} | 慢档占比 {summary['slow_ratio']:.1%}")
            for v in violations:
                print(f"  [{v['severity']}] {v['description']}")
        return 0 if passed else 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
