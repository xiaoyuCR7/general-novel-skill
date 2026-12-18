#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_text.py — 章节机械闸口 v3.1（纯标准库，无第三方依赖）。

检查四类确定性问题：
  1. 字数：是否达到平台/更新计划要求的上下限（按非空白字符数与汉字数统计）。
  2. 一级禁用词：AI 高频口癖（清单见 references/craft/anti-ai-style.md）。
     自动加载书籍工程的题材专属词表：依次尝试 正文/禁用词.txt、设定/禁用词.txt。
     v3.0：禁用词.txt 中 ! 前缀的行表示豁免词（加入白名单）。
  3. 毒句式：高置信度的 AI 腔句式模式（正则），含 v2.1 扩充的实战漏网句式。
  4. 伏笔超期（可选）：--ledger 指向伏笔台账，--current-chapter 给出当前章号，
     超期未回收报 FAIL，临近回收窗口报 WARN。

v3.1 新增能力：
  - 多维退化检测（scan_degradation）：不再只看禁用词频次，而是从五个维度
    综合判断「文本是否在退化」——
      ① 禁用词退化：同一禁用词 >3 次
      ② 句式退化：同一句首模式（前6字）≥4 句连排
      ③ 段落退化：连续 ≥3 段长度差 ≤5 字（AI 排比段落典型特征）
      ④ 情绪词退化：同一情绪词在全章出现 ≥4 次（泛化失焦）
      ⑤ 动词退化：同一动作动词在全章出现 ≥8 次（复读指纹）
  - 碎句号双门槛增强：在原句数门槛基础上增加「短句字数占比 ≥60%」
    作为第二门槛，降低误报率（对话密集的章节短句多但不是电报体）。
  - --degradation 子命令：输出退化检测专项报告。

v3.0 新增能力：
  - 扩展 AI 模式检测维度（7 类段落级检测）：
      微动作复读（段内「了下/了一下」≥3 次，电报体指纹）
      抽象总结复读（段内「命运/齿轮/才刚刚开始/一切/注定」≥2 个关键词）
      套词密度（15 个比喻套词的段落密度）
      解释链密度（连续 ≥3 句含因果/解释标记）
      监控动作清单（连续 ≥3 句「主语+动词」同一句式开头）
      引号强调滥用（同一自然段内引号内容 ≥4 个且非对话）
      工程词泄漏扩展（细纲/情节点/章纲/大纲/读者/作者/本章目标/伏笔/钩子等）
  - 新增 --deslop 模式：量化六级打分
      （禁用词密度/连续排比段数/心理词占比/对话标签密度/平均段落句数/重复描写密度），
      输出轻/中/重分级建议。
  - 新增 --whitelist 参数：显式指定白名单文件路径；
      设定/禁用词.txt 中 ! 前缀的行自动作为豁免词加载。

v2.1 新增能力：
  - 叙述/对话分离：引号（""「」）内为对话，引号外为叙述。多数 AI 腔规则只扫叙述
    （对话里口语化的「知道」「像」是正常中文），套词/毒句式在叙述中判 blocking、
    在对话中降 advisory。
  - 严重度分级：blocking（确定性 AI 腔，命中即改，计入未通过）与
    advisory（密度/读感提示，需人工判断，默认不计入未通过；--fail-on=all 时计入）。
  - 新增规则类别（叙述域）：
      blocking：否定排比（没有X，没有Y）、反序对比（是A，不是B）、音量反差腔
        （声音不大…却…）、预告式收尾（没人知道/才刚刚开始，文末窗口）、
        章尾状态总结体（这一夜注定/命运的齿轮，文末窗口）、Gate G 解释腔
        （她不知道的是/之所以…是因为/这意味着）、工程词泄漏（本章/伏笔/细纲/读者
        等写作工程词入正文）、拒绝语残留（作为AI/我无法…）。
      advisory：碎句号电报体（连续 ≥6 个 ≤5 字叙述短句）、长段落（>200 字）、
        微动作复读（V了下/了一下 高密度）、监控摄像头式动作清单、抽象总结密度
        （命运/棋局/前所未有…）、比喻密度、解释链密度、引号强调滥用、
        复读句（同句 ≥3 次）、结尾截断（末行无终止标点）。
  - Gate F 修复：末段判定在无空行分段的文本中正确取「最后若干行」，预览显示
    真正的结尾部分。
  - 门禁状态落盘（--gate-state）：把本次检查结果写入 追踪/门禁/gate_ch{N}.json
    （章节、时间戳、passed、blocking/advisory 计数、AI 味分数、章节文件 mtime）。
    写下一章前用 --verify-prev 查验上一章门禁：缺失/未通过/写后改动（mtime 不符）
    均判 FAIL。「欠账门」由此从文字约定变成跨会话可验证的机器状态。
  - 豁免标记：正文首 5 行内含 <!-- 闸口:跳过 --> 时整章跳过全部扫描（作者显式豁免）。
  - 退化检测增强：同一禁用词 >3 次 WARN + 复读句 + 截断 + 拒绝语 + 工程词泄漏。

--gate-report 输出完整 7 Gate + 扩充规则检测报告。
--style-stats 输出六维文风统计（平均句长/对话占比/段落中位长度/标点节奏/
高频词Top20/句式偏好），与 style_fingerprint.py 的 extract 输出一致。

用法：
  python3 scripts/check_text.py "正文/第037章_标题.md" --min-chars 2000 --max-chars 3500
  python3 scripts/check_text.py chapter.md --ledger "追踪/伏笔台账.md" --current-chapter 37
  python3 scripts/check_text.py chapter.md --gate-report --gate-state
  python3 scripts/check_text.py chapter.md --verify-prev --current-chapter 38
  python3 scripts/check_text.py chapter.md --style-stats
  python3 scripts/check_text.py chapter.md --deslop          # 六级量化打分
  python3 scripts/check_text.py chapter.md --whitelist "设定/豁免词.txt"

退出码：0 = 全部通过；1 = 有 blocking 命中/字数越限/伏笔超期/门禁查验失败
（--fail-on=all 时 advisory 也算）；2 = 参数/文件错误。
"""


import argparse
import os
import sys

# 确保从任意工作目录运行 python3 scripts/check_text.py 时都能找到同级包与模块
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

# 向下兼容：重导出所有原有公开与私有符号，供外部脚本、MCP 与测试直接导入
from text_checks import *  # noqa: F401, F403, E402
from text_checks import (  # noqa: E402
    _ABSTRACT_WORD_RE,
    _HAS_SF,
    _NEG,
    _TAG_CHUNK,
    _char_ngrams,
    _jaccard,
    _split_body_paragraphs,
    _whitelisted_spans,
    AI_SCORE_THRESHOLDS,
    BANNED_WORDS,
    count_chars,
    check_ledger,
    degradation_fingerprint,
    extract_chapter_number,
    find_whitelist,
    has_skip_marker,
    is_title_line,
    load_style_exemptions,
    load_whitelist,
    load_wordlist,
    auto_wordlists,
    print_ai_pattern_report,
    print_degradation_report,
    print_deslop_report,
    print_gate_report,
    print_style_stats,
    scan_abstract_words,
    scan_ai_patterns,
    scan_blocking_patterns,
    scan_degradation,
    scan_lines,
    scan_trailer,
    sf,
    SKIP_MARKER,
    verify_prev_gate,
    write_gate_state,
)

def main():
    # Windows 中文控制台默认 GBK 输出，在 Git Bash 等 UTF-8 终端下会乱码；统一按 UTF-8 输出
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass

    ap = argparse.ArgumentParser(
        description="章节机械闸口 v3.0：字数 + 禁用词 + 毒句式 + 7 Gate + 扩充规则 + 伏笔超期 + 门禁落盘 + 段落级AI模式检测 + deslop量化打分")
    ap.add_argument("file", help="章节正文文件路径（UTF-8）")
    ap.add_argument("--min-chars", type=int, default=0, help="字数下限（按非空白字符数，默认不检查）")
    ap.add_argument("--max-chars", type=int, default=0, help="字数上限（默认不检查）")
    ap.add_argument("--extra-words", default=None, help="追加禁用词表（每行一个词，# 开头为注释，! 前缀为豁免词）")
    ap.add_argument("--no-auto-words", action="store_true", help="禁用 正文/设定 目录词表的自动加载")
    ap.add_argument("--ledger", default=None, help="伏笔台账路径（配合 --current-chapter 检查超期）")
    ap.add_argument("--current-chapter", type=int, default=0, help="当前章号（检查伏笔超期/门禁落盘时必填）")
    ap.add_argument("--style-stats", action="store_true", help="输出六维文风量化统计（不影响通过判定）")
    ap.add_argument("--gate-report", action="store_true", help="输出 7 Gate + 扩充规则检测报告")
    ap.add_argument("--deslop", action="store_true",
                    help="输出六级量化打分（禁用词密度/连续排比/心理词占比/对话标签密度/段落句数/重复描写），轻/中/重分级")
    ap.add_argument("--degradation", action="store_true",
                    help="v3.1 输出多维退化检测专项报告（禁用词/句式/段落/情绪/动词五维度）")
    ap.add_argument("--ai-patterns", action="store_true",
                    help="v3.2 输出20种AI模式整合检测报告（含段落重复度/跳过密度/退化指纹）")
    ap.add_argument("--whitelist", default=None,
                    help="白名单文件路径（每行一个豁免词，# 注释）；设定/禁用词.txt 中 ! 前缀的行也会自动加入")
    ap.add_argument("--fail-on", choices=["blocking", "all"], default="blocking",
                    help="未通过口径：blocking=只计确定性命中（默认）；all=advisory 也计入")
    ap.add_argument("--max-avg-para", type=float, default=52.0,
                    help="竖屏均段长 advisory 告警阈值（默认 52.0 字，设为 0 关闭）")
    ap.add_argument("--check-abstract-words", action="store_true",
                    help="启用叙述域现代抽象/职场术语泄漏检测（古风/历史/严肃叙事建议开启，advisory）")
    ap.add_argument("--plain-text", action="store_true",
                    help="纯文本交付检查：连同首行标题一起检查残留 Markdown 标记")
    ap.add_argument("--gate-state", action="store_true",
                    help="把本次检查结果写入 追踪/门禁/gate_ch{N}.json（需 --current-chapter 或文件名含章号）")
    ap.add_argument("--verify-prev", action="store_true",
                    help="写本章前查验上一章门禁状态（欠账门；需 --current-chapter 或文件名含章号）")
    args = ap.parse_args()

    try:
        with open(args.file, "r", encoding="utf-8-sig") as f:
            text = f.read()
    except OSError as e:
        print(f"错误：无法读取文件 {args.file}: {e}", file=sys.stderr)
        return 2

    # 章号解析（--verify-prev / --gate-state 需要）
    chapter_no = args.current_chapter or extract_chapter_number(args.file)
    lines = text.splitlines()
    try:
        style_exemptions = load_style_exemptions(args.file, lines)
    except (OSError, ValueError) as e:
        print(f"错误：无法使用文风豁免：{e}", file=sys.stderr)
        if args.gate_state and chapter_no:
            write_gate_state(args.file, chapter_no, {
                "passed": False, "blocking": 1, "advisory": 0, "ai_score": 0.0,
                "categories": {"style_policy_error": 1},
            })
        return 2
    for record in style_exemptions:
        print(f"文风精确豁免：第{record['line']}行 [{record['rule']}] "
              f"{record['reason']}（授权：{record['authority']}）")

    # 欠账门：写本章前查验上一章
    if args.verify_prev:
        if not chapter_no:
            print("错误：--verify-prev 需要 --current-chapter 或文件名含「第XXX章」", file=sys.stderr)
            return 2
        ok, msgs = verify_prev_gate(args.file, chapter_no)
        print("欠账门查验（上一章门禁状态）：")
        for m in msgs:
            print(f"  {'[OK]' if ok else '[FAIL]'} {m}")
        if not ok:
            print("\n结果：未通过（欠账未清，禁止开写本章）")
            return 1
        print()

    # 豁免标记
    if has_skip_marker(text):
        print(f"检测到豁免标记 {SKIP_MARKER}，整章跳过扫描（作者显式豁免）")
        if args.gate_state and chapter_no:
            path = write_gate_state(args.file, chapter_no, {
                "passed": True, "blocking": 0, "advisory": 0, "ai_score": 0.0,
                "categories": {"skipped": 1},
            })
            print(f"门禁状态已写入：{path}")
        print("结果：通过（豁免）")
        return 0

    # 汇总禁用词表：内置 + 自动发现 + 显式指定
    words = list(BANNED_WORDS)
    wordlists = [] if args.no_auto_words else auto_wordlists(args.file)
    if args.extra_words:
        wordlists.append(args.extra_words)
    # v3.0：从词表加载的豁免词集合
    exemptions = set()
    for wl in wordlists:
        try:
            wl_words, wl_exemptions = load_wordlist(wl)
            words += wl_words
            exemptions |= wl_exemptions
            if wl_exemptions:
                print(f"已加载词表：{wl}（禁用词 {len(wl_words)}，豁免词 {len(wl_exemptions)}）")
            else:
                print(f"已加载词表：{wl}")
        except OSError as e:
            print(f"错误：无法读取词表 {wl}: {e}", file=sys.stderr)
            return 2

    # 白名单：v3.0 支持 --whitelist 显式指定 + 设定/禁用词.txt 中 ! 前缀 + 工程根 .deslop-whitelist
    whitelist = set(exemptions)
    wl_path = find_whitelist(args.file)
    if wl_path:
        try:
            whitelist |= load_whitelist(wl_path)
            print(f"已加载白名单：{wl_path}（{len(whitelist)} 词）")
        except OSError as e:
            print(f"警告：无法读取白名单 {wl_path}: {e}", file=sys.stderr)
    if args.whitelist:
        try:
            whitelist |= load_whitelist(args.whitelist)
            print(f"已加载白名单：{args.whitelist}（合并后 {len(whitelist)} 词）")
        except OSError as e:
            print(f"错误：无法读取白名单 {args.whitelist}: {e}", file=sys.stderr)
            return 2

    # 去重禁用词（保留顺序）
    seen = set()
    dedup_words = []
    for w in words:
        if w not in seen:
            seen.add(w)
            dedup_words.append(w)
    words = dedup_words

    # 字数按正文计：首行是章节标题时不计入，与平台和章纲的口径一致。
    body_text = "\n".join(lines[1:]) if lines and is_title_line(1, lines[0]) else text
    non_ws, cjk = count_chars(body_text)
    print(f"字数：{non_ws}（正文非空白字符，不含标题行）/ {cjk}（汉字）")
    if args.style_stats:
        print_style_stats(text)

    # v3.0 --deslop 模式：六级量化打分
    if args.deslop:
        deslop_detail = print_deslop_report(text, words, whitelist)

    # v3.1 --degradation 模式：多维退化检测
    if args.degradation:
        print_degradation_report(text, words, whitelist)

    if args.ai_patterns:
        print_ai_pattern_report(text, lines, words, whitelist, style_exemptions)
        # 退化指纹
        deg_hits = scan_degradation(text, words, whitelist)
        ai_hits = scan_ai_patterns(text, lines, words, whitelist, style_exemptions)
        fp = degradation_fingerprint(deg_hits, ai_hits)
        print(f"\n  退化指纹: {fp['fingerprint']}")
        print(f"  AI指纹:   {fp['ai_fingerprint']}")
        print(f"  组合哈希: {fp['combined_hash']}")
        print(f"  严重度:   {fp['severity']}")

    failed = False
    stats = {"blocking": 0, "advisory": 0, "ai_score": 0.0, "categories": {}}

    if args.min_chars and non_ws < args.min_chars:
        print(f"[FAIL] 字数不足：{non_ws} < 下限 {args.min_chars}（差 {args.min_chars - non_ws} 字）；"
              "按章纲各情节点的预算对账，缺口补在缺回合的情节点里，不在章末加感想、不新增事件")
        failed = True
    if args.max_chars and non_ws > args.max_chars:
        print(f"[FAIL] 字数超限：{non_ws} > 上限 {args.max_chars}")
        failed = True

    abs_hits = scan_abstract_words(lines) if args.check_abstract_words else []
    if args.gate_report:
        stats = print_gate_report(
            text, lines, words, whitelist, non_ws, style_exemptions,
            max_avg_para=args.max_avg_para, plain_text=args.plain_text,
        )
        if stats["blocking"]:
            failed = True
        if abs_hits:
            print("\n【现代抽象词泄漏检测】（advisory，对话域已豁免）")
            print(f"  命中 {len(abs_hits)} 处：")
            for ln, word, content, _ in abs_hits:
                preview = content if len(content) <= 60 else content[:60] + "..."
                print(f"    第{ln}行 [advisory] {word}：{preview}")
            stats["advisory"] = stats.get("advisory", 0) + len(abs_hits)
            stats["abstract_words_advisory"] = len(abs_hits)
        if args.fail_on == "all" and stats["advisory"]:
            failed = True
    else:
        banned_hits, toxic_hits = scan_lines(lines, words, whitelist, style_exemptions)
        blocking_hits = scan_blocking_patterns(lines, style_exemptions)
        trailer_hits = scan_trailer(text)
        hits = ([(ln, "禁用词", w, line, sev) for ln, w, line, sev in banned_hits]
                + [(ln, "毒句式", f"{label}: {match}", line, sev)
                   for ln, _, label, match, line, sev in toxic_hits]
                + [(ln, "解释腔/工程词/拒绝语", f"{label}: {match}", line, "blocking")
                   for ln, _, label, match, line in blocking_hits]
                + [(0, "文末窗口", f"{label}: {match}", "", "blocking")
                   for label, match in trailer_hits]
                + [(ln, "现代抽象词", word, content, "advisory")
                   for ln, word, content, _ in abs_hits])
        if hits:
            n_blocking = sum(1 for h in hits if h[4] == "blocking")
            if n_blocking:
                failed = True
            if args.fail_on == "all" and len(hits) > n_blocking:
                failed = True
            print(f"\n命中 {len(hits)} 处（blocking {n_blocking} / advisory {len(hits) - n_blocking}，需人工改写）：")
            for lineno, kind, word, line, sev in hits:
                loc = f"第{lineno}行" if lineno else "文末"
                preview = line if len(line) <= 60 else line[:57] + "..."
                print(f"  {loc} [{sev}] [{kind}] {word}\n      {preview}")
            stats = {"blocking": n_blocking, "advisory": len(hits) - n_blocking,
                     "ai_score": 0.0, "categories": {}}

    if args.ledger:
        if not chapter_no:
            print("错误：--ledger 需配合 --current-chapter 使用", file=sys.stderr)
            return 2
        try:
            fails, warns = check_ledger(args.ledger, chapter_no)
        except OSError as e:
            print(f"错误：无法读取台账 {args.ledger}: {e}", file=sys.stderr)
            return 2
        for w in warns:
            print(f"[WARN] 伏笔临近回收窗口：{w}")
        if fails:
            failed = True
            print(f"\n伏笔超期 {len(fails)} 项（需处理后开写下一章）：")
            for item in fails:
                print(f"  [FAIL] {item}")

    # 门禁状态落盘
    if args.gate_state:
        if not chapter_no:
            print("错误：--gate-state 需要 --current-chapter 或文件名含「第XXX章」", file=sys.stderr)
            return 2
        path = write_gate_state(args.file, chapter_no, {
            "passed": not failed,
            "blocking": stats.get("blocking", 0),
            "advisory": stats.get("advisory", 0),
            "ai_score": stats.get("ai_score", 0.0),
            "style_exemptions": style_exemptions,
            "categories": {k: v for k, v in stats.items()
                           if k not in ("blocking", "advisory", "ai_score", "categories")},
        })
        print(f"门禁状态已写入：{path}")

    if failed:
        print("\n结果：未通过")
        return 1
    print("结果：通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
