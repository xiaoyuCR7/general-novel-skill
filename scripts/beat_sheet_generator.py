#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""beat_sheet_generator.py — Beat Sheet（分镜表）生成器 v1.0（纯标准库，无第三方依赖）。

将复杂章节拆解为多个 Beat（节拍），每个 Beat 是一个独立的叙事单元。
配合 beat-pipeline.md 工作流使用，解决 AI 单次生成长章节时容易压缩剧情、
跳过细节的问题。

三个核心子命令：
  generate  — 从章纲生成 Beat Sheet（读取章纲，按场景/情绪转折拆分为 3-7 个 Beat）
  expand    — 为指定 Beat 生成扩写提示（角色/场景/情绪/动作/对话五维度提示）
  validate  — 校验合成稿（检查 Beat 覆盖度、字数分布、情绪曲线连贯性）

Beat Sheet 产出为 JSON 格式，存入 `追踪/beat_sheets/beat_ch{N}.json`。
expand 产出为 Markdown 格式提示，直接输出到终端。
validate 产出为 JSON 格式校验报告，同时更新 Beat Sheet 中的 validation 字段。

用法：
  python scripts/beat_sheet_generator.py generate "{书名目录}" --chapter 37
  python scripts/beat_sheet_generator.py expand "{书名目录}" --chapter 37 --beat 2
  python scripts/beat_sheet_generator.py validate "{书名目录}" --chapter 37 --manuscript "正文/第037章_标题.md"
"""

import argparse
import json
import sys
from pathlib import Path

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from beat_sheet_pkg import (  # noqa: E402,F401
    BEAT_SHEET_DIR,
    EMOTION_KEYWORDS,
    PACE_LEVELS,
    SCENE_BREAK_MARKERS,
    SCENE_TYPE_KEYWORDS,
    VERSION,
    _check_beat_coverage,
    _check_char_distribution,
    _check_char_distribution_validation,
    _check_emotion_curve_validation,
    _check_emotion_flow,
    _extract_hook,
    _extract_match_keywords,
    _generate_beat_name,
    _generate_expand_prompt,
    _infer_next_emotion,
    _lookup_char_state,
    _segment_manuscript_by_beats,
    allocate_chars_by_complexity,
    cmd_expand,
    cmd_generate,
    cmd_validate,
    count_chinese_chars,
    detect_scene_breaks,
    extract_chapter_title,
    extract_emotion_from_text,
    extract_key_elements,
    extract_pace_level,
    extract_scene_type_from_text,
    extract_target_chars,
    find_book_dir,
    find_manuscript_file,
    find_outline_file,
    get_emotion_techniques,
    get_emotion_transition,
    load_json,
    parse_outline_sections,
    read_text,
    save_json,
)


def main():
    # Windows 中文控制台默认 GBK 输出，在 Git Bash 等 UTF-8 终端下会乱码；统一按 UTF-8 输出
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    parser = argparse.ArgumentParser(
        description="Beat Sheet（分镜表）生成器 — 将章节拆解为独立叙事单元",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python scripts/beat_sheet_generator.py generate "{书名目录}" --chapter 37
  python scripts/beat_sheet_generator.py expand "{书名目录}" --chapter 37 --beat 2
  python scripts/beat_sheet_generator.py validate "{书名目录}" --chapter 37 --manuscript "正文/第037章_标题.md"
        """,
    )
    sub = parser.add_subparsers(dest="command")

    # generate
    p_gen = sub.add_parser("generate", help="从章纲生成 Beat Sheet")
    p_gen.add_argument("book_dir", help="书籍工程目录")
    p_gen.add_argument("--chapter", type=int, required=True, help="章节号")
    p_gen.add_argument("--json", action="store_true", help="输出 JSON 格式")

    # expand
    p_exp = sub.add_parser("expand", help="为指定 Beat 生成五维度扩写提示")
    p_exp.add_argument("book_dir", help="书籍工程目录")
    p_exp.add_argument("--chapter", type=int, required=True, help="章节号")
    p_exp.add_argument("--beat", type=int, required=True, help="Beat 编号")
    p_exp.add_argument("--output", help="输出文件路径（默认输出到终端）")

    # validate
    p_val = sub.add_parser("validate", help="校验合成稿与 Beat Sheet 的一致性")
    p_val.add_argument("book_dir", help="书籍工程目录")
    p_val.add_argument("--chapter", type=int, required=True, help="章节号")
    p_val.add_argument("--manuscript", help="合成稿文件路径（默认自动查找）")
    p_val.add_argument("--json", action="store_true", help="输出 JSON 格式")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(2)

    book_dir = find_book_dir(args.book_dir)
    if not book_dir:
        print("错误：未找到书籍工程目录（需包含 大纲/ 和 追踪/ 子目录）", file=sys.stderr)
        sys.exit(1)

    # ---- generate ----
    if args.command == "generate":
        result = cmd_generate(book_dir, args.chapter, args)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            if not result.get("ok"):
                print(f"错误：{result.get('error', '生成失败')}", file=sys.stderr)
                sys.exit(1)
            bs = result["beat_sheet"]
            print(f"=== Beat Sheet 已生成 — 第{bs['chapter']}章「{bs['title']}」===")
            print(f"节奏档位：{bs.get('pace_level', '?')}")
            print(f"总 Beat 数：{bs['total_beats']}")
            print(f"目标字数：{bs['target_chars']}")
            print(f"情绪曲线：{' → '.join(bs['emotion_curve'])}")
            print(f"字数分布：{bs['validation']['char_distribution']}")
            print(f"情绪连贯：{bs['validation']['emotion_flow']}")
            print()
            for beat in bs["beats"]:
                print(f"  Beat {beat['id']}：{beat['name']}")
                print(f"    类型：{beat['scene_type']} | 情绪：{beat['emotion']} | 字数：{beat['target_chars']}")
                if beat.get("key_elements"):
                    print(f"    元素：{', '.join(beat['key_elements'])}")
                if beat.get("hook"):
                    print(f"    钩子：{beat['hook']}")
            print()
            print(f"输出文件：{result['output_file']}")

    # ---- expand ----
    elif args.command == "expand":
        result = cmd_expand(book_dir, args.chapter, args.beat, args)
        if not result.get("ok"):
            print(f"错误：{result.get('error', '扩写失败')}", file=sys.stderr)
            sys.exit(1)
        prompt = result["prompt"]
        if args.output:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(prompt, encoding="utf-8")
            print(f"扩写提示已写入 {out_path}")
        else:
            print(prompt)

    # ---- validate ----
    elif args.command == "validate":
        result = cmd_validate(book_dir, args.chapter, args)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            if not result.get("ok"):
                print(f"错误：{result.get('error', '校验失败')}", file=sys.stderr)
                sys.exit(1)
            print(f"=== Beat Sheet 校验 — 第{args.chapter}章 ===")
            print(f"正文文件：{result.get('manuscript_file', '?')}")
            print(f"正文字符数：{result.get('manuscript_chars', 0)}（中文 {result.get('manuscript_chinese_chars', 0)}）")
            print()

            # 覆盖度
            cov = result["coverage"]
            print(f"Beat 覆盖度：{cov['covered']}/{cov['total']} ({cov['coverage_ratio']*100:.0f}%)")

            # 字数分布
            char_dist = result["char_distribution"]
            print(f"字数偏差：总目标 {char_dist['total_target']}，总实际 {char_dist['total_actual']}（{char_dist['overall_deviation']*100:+.0f}%）")
            for detail in char_dist.get("beat_details", []):
                status_icon = "OK" if detail["status"] == "ok" else "!!"
                print(f"  [{status_icon}] Beat {detail['beat_id']}：目标 {detail['target_chars']} / 实际 {detail['actual_chars']}（{detail['deviation']*100:+.0f}%）")

            # 情绪曲线
            emotion_check = result["emotion_curve_check"]
            print(f"情绪连贯性：{emotion_check['status']}")
            for idx, trans in enumerate(emotion_check.get("transitions", []), start=1):
                if trans["abrupt"]:
                    print(f"  !! Beat {idx + 1}：{trans['from']} → {trans['to']}（突变）")

            # 警告
            if result["warnings"]:
                print(f"\n警告（{result['warning_count']} 条）：")
                for w in result["warnings"]:
                    print(f"  - {w}")
            else:
                print("\n校验通过，无警告。")

            print(f"\nBeat Sheet 已更新：{result.get('updated_beat_sheet', '')}")


if __name__ == "__main__":
    sys.exit(main())
