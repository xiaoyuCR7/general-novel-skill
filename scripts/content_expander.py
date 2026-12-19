#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""content_expander.py — 智能内容扩充引擎 v2.0（纯标准库，无第三方依赖）。

当章节字数不足时，不是简单追加指令，而是根据上下文智能识别可扩充维度，
输出结构化的扩充建议。v2.0 在 v1.0 五种策略基础上新增三种，并引入优先级
分析引擎、策略冲突检测、智能融合推荐和具体化建议生成。

八种扩充策略：
  1. 场景扩充（scene_expansion）：环境/感官/空间细节不足时触发
  2. 对话丰富（dialogue_enrichment）：对话占比偏低或对话过于简短时触发
  3. 心理深度（psychological_depth）：关键情绪节点缺乏内心活动时触发
  4. 动作细节（action_detail）：打斗/冲突场景动作描写不足时触发
  5. 过渡润滑（transition_smoothing）：场景切换突兀时触发
  6. 世界观植入（worldbuilding）：设定信息可自然融入的位置
  7. 伏笔埋设（foreshadowing）：适合植入微型伏笔的节点
  8. 感官通感（synesthesia）：多感官交叉描写增强沉浸感

v2.0 新增能力：
  - 章节类型自动推断（战斗/情感/过渡/悬疑/世界观）
  - 优先级分析引擎（根据章节类型+字数缺口计算权重）
  - 策略冲突检测与智能融合（1主+2辅组合推荐）
  - 具体化扩充建议（位置+方向+示例）
  - 扩充方案完整生成（主策略+辅助策略+具体建议+预估增字）

输出：
  - 结构化 JSON 报告（可被其他脚本消费）
  - 人类可读的扩充建议（Markdown 格式）

用法：
  python3 scripts/content_expander.py analyze chapter.md --target 3000
  python3 scripts/content_expander.py suggest chapter.md --strategy scene_expansion
  python3 scripts/content_expander.py priority chapter.md --target 3000
  python3 scripts/content_expander.py expand chapter.md --target 3000
"""

import argparse
import json
import sys
from pathlib import Path

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from content_expander_pkg import (  # noqa: E402,F401
    ACTION_KEYWORDS,
    BASE_PRIORITY_BY_TYPE,
    CHAPTER_TYPES,
    EXPANSION_EFFICIENCY,
    FORESHADOWING_KEYWORDS,
    MAX_DIALOGUE_RATIO,
    MIN_DIALOGUE_RATIO,
    MIN_PARAGRAPH_LENGTH,
    PSYCH_KEYWORDS,
    QUOTE_PATTERN,
    SCENE_KEYWORDS,
    SENSE_KEYWORDS,
    STRATEGY_CONFLICTS,
    STRATEGY_NAMES,
    TRANSITION_MARKERS,
    VERSION,
    WORLDBUILDING_KEYWORDS,
    _describe_location,
    analyze_action_detail,
    analyze_dialogue_quality,
    analyze_foreshadowing,
    analyze_psychological_depth,
    analyze_scene_depth,
    analyze_synesthesia,
    analyze_text,
    analyze_transitions,
    analyze_worldbuilding,
    calculate_dialogue_ratio,
    calculate_priorities,
    check_conflict,
    count_chars,
    count_chinese_chars,
    extract_dialogues,
    generate_concrete_suggestions,
    generate_expansion_plan,
    generate_suggestions,
    infer_chapter_type,
    keyword_density,
    load_text,
    recommend_strategy_combo,
    split_paragraphs,
)

def main():
    # Windows 中文控制台默认 GBK 输出，在 Git Bash 等 UTF-8 终端下会乱码；统一按 UTF-8 输出
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    parser = argparse.ArgumentParser(
        description="智能内容扩充引擎 v2.0 — 分析章节并给出结构化扩充建议",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command")

    # analyze 命令
    p_analyze = sub.add_parser("analyze", help="全面分析文本并输出扩充建议")
    p_analyze.add_argument("file", help="章节文件路径")
    p_analyze.add_argument("--target", type=int, default=3000, help="目标字数（默认 3000）")
    p_analyze.add_argument("--type", choices=CHAPTER_TYPES, help="章节类型（默认自动推断）")
    p_analyze.add_argument("--json", action="store_true", help="输出 JSON 格式")
    p_analyze.add_argument("--output", help="输出文件路径（默认 stdout）")

    # suggest 命令
    p_suggest = sub.add_parser("suggest", help="针对特定策略生成详细建议")
    p_suggest.add_argument("file", help="章节文件路径")
    p_suggest.add_argument("--strategy", choices=list(STRATEGY_NAMES.keys()),
                          required=True, help="扩充策略")
    p_suggest.add_argument("--target", type=int, default=3000, help="目标字数")
    p_suggest.add_argument("--num", type=int, default=4, help="建议条数（默认 4）")

    # priority 命令
    p_priority = sub.add_parser("priority", help="输出策略优先级分析")
    p_priority.add_argument("file", help="章节文件路径")
    p_priority.add_argument("--target", type=int, default=3000, help="目标字数")
    p_priority.add_argument("--type", choices=CHAPTER_TYPES, help="章节类型（默认自动推断）")
    p_priority.add_argument("--json", action="store_true", help="输出 JSON 格式")

    # expand 命令
    p_expand = sub.add_parser("expand", help="生成完整扩充方案")
    p_expand.add_argument("file", help="章节文件路径")
    p_expand.add_argument("--target", type=int, default=3000, help="目标字数")
    p_expand.add_argument("--type", choices=CHAPTER_TYPES, help="章节类型（默认自动推断）")
    p_expand.add_argument("--json", action="store_true", help="输出 JSON 格式")
    p_expand.add_argument("--output", help="输出文件路径（默认 stdout）")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    if args.command == "analyze":
        text = load_text(args.file)
        analysis = analyze_text(text, args.target, getattr(args, "type", None))
        analysis["file"] = args.file

        if args.json:
            output = json.dumps(analysis, ensure_ascii=False, indent=2)
        else:
            output = generate_suggestions(analysis)

        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
            print(f"报告已写入 {args.output}")
        else:
            print(output)

    elif args.command == "suggest":
        text = load_text(args.file)
        paragraphs = split_paragraphs(text)
        suggestions = generate_concrete_suggestions(args.strategy, paragraphs, text, args.num)
        print(json.dumps(suggestions, ensure_ascii=False, indent=2))

    elif args.command == "priority":
        text = load_text(args.file)
        paragraphs = split_paragraphs(text)
        chapter_type = getattr(args, "type", None)
        priorities = calculate_priorities(text, paragraphs, args.target, chapter_type)
        inferred_type, type_scores = infer_chapter_type(text, paragraphs)

        if args.json:
            result = {
                "chapter_type": chapter_type or inferred_type,
                "inferred_type": inferred_type,
                "type_scores": type_scores,
                "priorities": [
                    {"code": code, "name": STRATEGY_NAMES.get(code, code),
                     "weight": weight, "reason": reason}
                    for code, weight, reason in priorities
                ],
            }
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"章节类型：{chapter_type or inferred_type}（推断：{inferred_type}）")
            print(f"类型置信度：{ {k: round(v, 4) for k, v in type_scores.items()} }")
            print()
            print("策略优先级排序：")
            for i, (code, weight, reason) in enumerate(priorities, 1):
                name = STRATEGY_NAMES.get(code, code)
                print(f"  {i}. {name} ({code}) — 权重: {weight}")
                print(f"     理由: {reason}")

    elif args.command == "expand":
        text = load_text(args.file)
        analysis = analyze_text(text, args.target, getattr(args, "type", None))
        analysis["file"] = args.file

        if args.json:
            output = json.dumps(analysis, ensure_ascii=False, indent=2)
        else:
            output = generate_expansion_plan(analysis)

        if args.output:
            Path(args.output).write_text(output, encoding="utf-8")
            print(f"方案已写入 {args.output}")
        else:
            print(output)


if __name__ == "__main__":
    main()
