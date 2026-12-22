#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""quality_score.py — 章节文本统计观察 v1.0（纯标准库，无第三方依赖）。

从多个维度统计章节正文，输出兼容旧版的启发式加权分和维度雷达。
结果可落盘到 追踪/质量评分/quality_ch{N}.json，供 trend 汇总统计趋势。
本脚本不执行独立机器门禁或语义审稿，两者均明确记录为 not_run。
total_score、grade、passed 仅解释统计规则，不能代表文学质量或审稿结论。

七维评分体系（每维 0-100，加权求总分）：
  1. 用词句式统计 (权重 20%) — 本地词表和句式匹配，不调用 check_text.py
  2. 节奏统计     (权重 15%) — 长度/转换词/配额表近似，不调用 rhythm_guard.py
  3. 文风指标偏离 (权重 15%) — 本地指标与可选文风锚的近似比较
  4. 情绪词与动作词统计 (权重 15%) — 词表、标点命中，不判断情感效果
  5. 结构标记统计 (权重 15%) — 四段位置的关键词匹配，不判断因果或闭合
  6. 对话统计     (权重 10%) — 对话占比/标签密度/词表命中
  7. 阅读形式统计 (权重 10%) — 段落长度/句长分布/过渡词密度

统计分段（保留旧等级字母，不作为文学等级）：
  85-100 A；70-84 B；55-69 C；40-54 D；0-39 F。

子命令：
  score    评分单章，输出 JSON 报告 + 可选 Markdown 摘要
  trend    汇总多章评分趋势（折线图文本 + 均值/方差）

用法：
  python3 scripts/quality_score.py score "正文/第037章.md" --chapter 37
  python3 scripts/quality_score.py score "正文/第037章.md" --chapter 37 --book-dir "."
  python3 scripts/quality_score.py trend --book-dir "." --from 30 --to 40

score 退出码：0 = 达到统计阈值 55；1 = 低于统计阈值；2 = 参数/文件错误。
trend 退出码：0 = 成功读取统计报告；2 = 参数/文件错误。均不表示审稿通过。
为保持现有退出码兼容，--threshold 仍为保留参数，不改变固定阈值 55。
"""


import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from quality_score_pkg import (  # noqa: E402,F401
    AI_HIGH_FREQ_WORDS,
    AI_TOXIC_PATTERNS,
    DEFAULT_THRESHOLD,
    DIMENSIONS,
    EMOTION_LIMITATIONS,
    ENGINEERING_WORDS,
    GRADE_THRESHOLDS,
    OPENING_CONFLICT_RE,
    OPENING_HOOK_WINDOW,
    SCORE_DIR,
    SCORE_LIMITATIONS,
    SCORE_SCOPE,
    VERSION,
    clamp_score,
    count_chars,
    extract_dialogue,
    get_grade,
    load_json,
    observation_boundary,
    read_text,
    split_paragraphs,
    split_sentences,
    statistical_issue,
    parse_style_anchor,
    score_ai_control,
    score_rhythm,
    score_style_consistency,
    check_opening_hook_density,
    score_dialogue,
    score_emotional_impact,
    score_readability,
    score_structure,
    analyze_trend,
    format_markdown_report,
    format_trend_markdown,
    score_chapter,
)

def cmd_score(args: argparse.Namespace) -> int:
    if getattr(args, "threshold", DEFAULT_THRESHOLD) != DEFAULT_THRESHOLD:
        print(
            f"提示: --threshold 为兼容保留参数，统计阈值固定为 {DEFAULT_THRESHOLD}",
            file=sys.stderr,
        )
    file_path = Path(args.file)
    text = read_text(file_path)
    if text is None:
        print(json.dumps({"error": f"无法读取文件: {file_path}"}, ensure_ascii=False), file=sys.stderr)
        return 2

    book_dir = Path(args.book_dir) if args.book_dir else None

    result = score_chapter(text, args.chapter, book_dir, str(file_path))

    # 落盘
    if book_dir:
        score_dir = book_dir / SCORE_DIR
        score_dir.mkdir(parents=True, exist_ok=True)
        score_file = score_dir / f"quality_ch{args.chapter}.json"
        with open(score_file, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

    if args.markdown:
        print(format_markdown_report(result))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))

    return 0 if result["passed"] else 1


def cmd_trend(args: argparse.Namespace) -> int:
    book_dir = Path(args.book_dir)
    if not book_dir.exists():
        print(json.dumps({"error": f"目录不存在: {book_dir}"}, ensure_ascii=False), file=sys.stderr)
        return 2

    trend = analyze_trend(book_dir, args.from_ch, args.to_ch)

    if args.markdown:
        print(format_trend_markdown(trend))
    else:
        print(json.dumps(trend, ensure_ascii=False, indent=2))

    return 0 if trend.get("ok") else 2


def main():
    # Windows 中文控制台默认 GBK 输出，在 Git Bash 等 UTF-8 终端下会乱码；统一按 UTF-8 输出
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    parser = argparse.ArgumentParser(
        description="章节启发式统计观察 v1.0；不执行独立机器门禁或语义审稿。",
        epilog="score: 0=达到统计阈值55，1=低于统计阈值，2=参数/文件错误；"
               "trend: 0=读取成功，2=参数/文件错误。退出码均不代表文学验收。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command")

    # score
    score_parser = subparsers.add_parser("score", help="统计单章（不执行语义审稿）")
    score_parser.add_argument("file", help="章节文件路径")
    score_parser.add_argument("--chapter", type=int, required=True, help="章节号")
    score_parser.add_argument("--book-dir", help="书籍工程目录（用于加载文风锚/配额等）")
    score_parser.add_argument("--markdown", action="store_true", help="输出 Markdown 格式")
    score_parser.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD,
                              help=f"兼容保留参数，不改变现有固定统计阈值 {DEFAULT_THRESHOLD}")

    # trend
    trend_parser = subparsers.add_parser("trend", help="多章启发式统计趋势（不推断文学质量）")
    trend_parser.add_argument("--book-dir", required=True, help="书籍工程目录")
    trend_parser.add_argument("--from", dest="from_ch", type=int, required=True, help="起始章号")
    trend_parser.add_argument("--to", dest="to_ch", type=int, required=True, help="结束章号")
    trend_parser.add_argument("--markdown", action="store_true", help="输出 Markdown 格式")

    args = parser.parse_args()

    if args.command == "score":
        sys.exit(cmd_score(args))
    elif args.command == "trend":
        sys.exit(cmd_trend(args))
    else:
        parser.print_help()
        sys.exit(2)


if __name__ == "__main__":
    main()
