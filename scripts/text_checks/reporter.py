# -*- coding: utf-8 -*-
"""reporter.py — 门禁状态落盘/查验与各类检查报告格式化输出。"""

import datetime
import hashlib
import json
import os
import re
import statistics
import sys
from pathlib import Path

# 确保 scripts/ 在 sys.path 中，以便导入同级的 config 与 style_fingerprint
_SCRIPTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

try:
    from config import AI_SCORE_THRESHOLDS
except ImportError:
    AI_SCORE_THRESHOLDS = {"low": 20, "medium": 40, "high": 100}

try:
    import style_fingerprint as sf
    _HAS_SF = True
except Exception:  # 导入失败时退回内置三维度统计，保证脚本可独立运行
    sf = None
    _HAS_SF = False

from .ai_scanners import scan_ai_patterns
from .paragraphs import count_chars
from .degradation import deslop_score, scan_degradation
from .scanners import (
    scan_blocking_patterns,
    scan_density,
    scan_gate_c,
    scan_gate_f,
    scan_lines,
    scan_paragraph_tics,
    scan_structure,
    scan_trailer,
)
from .whitelist import find_non_whitelisted_spans


# ---------- 门禁状态落盘 ----------

def extract_chapter_number(path):
    """从文件名提取章号（第XXX章），找不到返回 None。"""
    base = os.path.basename(path)
    m = re.search(r"第\s*(\d+)\s*章", base)
    return int(m.group(1)) if m else None


def gate_dir_for(chapter_path):
    """门禁目录：章节文件上一级目录的 追踪/门禁/（书籍工程布局）。"""
    book_root = os.path.dirname(os.path.dirname(os.path.abspath(chapter_path)))
    return os.path.join(book_root, "追踪", "门禁")


def write_gate_state(chapter_path, chapter_no, result):
    """把检查结果写入 追踪/门禁/gate_ch{N}.json。rhythm 段由 rhythm_guard 合并。"""
    gdir = gate_dir_for(chapter_path)
    os.makedirs(gdir, exist_ok=True)
    path = os.path.join(gdir, f"gate_ch{chapter_no}.json")
    existing = {}
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                existing = json.load(f)
        except (OSError, ValueError):
            existing = {}
    st = os.stat(chapter_path)
    state = {
        "chapter": chapter_no,
        "chapter_file": os.path.basename(chapter_path),
        "chapter_mtime": st.st_mtime,
        "chapter_sha256": hashlib.sha256(Path(chapter_path).read_bytes()).hexdigest(),
        "checked_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "passed": result["passed"],
        "blocking": result["blocking"],
        "advisory": result["advisory"],
        "ai_score": result["ai_score"],
        "categories": result["categories"],
        "style_exemptions": result.get("style_exemptions", []),
    }
    if isinstance(existing.get("rhythm"), dict):
        state["rhythm"] = existing["rhythm"]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    return path


def verify_prev_gate(chapter_path, current_chapter):
    """查验上一章门禁状态，返回 (ok, messages)。

    判定：gate_ch{N-1}.json 必须存在、passed 为 true、且章节文件 mtime 与记录一致
    （防止过闸后又改动正文不重扫）。上一章正文文件缺失时只做存在性+passed 查验。
    """
    prev = current_chapter - 1
    if prev < 1:
        return True, ["第 1 章无需查验上一章门禁"]
    gdir = gate_dir_for(chapter_path)
    path = os.path.join(gdir, f"gate_ch{prev}.json")
    if not os.path.isfile(path):
        return False, [f"上一章（第{prev}章）门禁状态缺失：{path}；"
                       f"先对上一章运行 --gate-report --gate-state 补账"]
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            state = json.load(f)
    except (OSError, ValueError) as e:
        return False, [f"上一章门禁文件损坏：{e}"]
    msgs = []
    ok = True
    if not state.get("passed"):
        ok = False
        msgs.append(f"上一章（第{prev}章）门禁未通过（blocking={state.get('blocking')}），"
                    f"欠账未清，禁止开写本章")
    rhythm = state.get("rhythm")
    if isinstance(rhythm, dict) and rhythm.get("passed") is False:
        ok = False
        msgs.append(f"上一章节奏配额检查未通过（fails={rhythm.get('fails')}），欠账未清，禁止开写本章")
    prev_file = state.get("chapter_file")
    recorded_mtime = state.get("chapter_mtime")
    if prev_file and recorded_mtime:
        book_root = os.path.dirname(os.path.dirname(os.path.abspath(chapter_path)))
        prev_path = os.path.join(book_root, "正文", prev_file)
        if os.path.isfile(prev_path):
            actual = os.stat(prev_path).st_mtime
            digest = state.get("chapter_sha256")
            changed = (hashlib.sha256(Path(prev_path).read_bytes()).hexdigest() != digest
                       if digest else abs(actual - float(recorded_mtime)) > 1.0)
            if changed:
                ok = False
                msgs.append(f"上一章正文在过闸后有改动（{prev_file}），需重跑门禁")
    if ok:
        msgs.append(f"上一章（第{prev}章）门禁已通过"
                    f"（checked_at: {state.get('checked_at', '?')}）")
        if isinstance(rhythm, dict):
            msgs.append("上一章节奏配额检查已通过")
    return ok, msgs



def print_deslop_report(text, words, whitelist):
    """输出 --deslop 六级量化打分报告。"""
    detail, level, advice = deslop_score(text, words, whitelist)
    sep = "=" * 16
    print(f"\n{sep} Deslop 六级量化打分 {sep}")
    print(f"  1. 禁用词密度   : {detail['banned_density']:>5.1f}/100"
          f"  （命中 {detail['raw']['banned_count']} 处，{detail['raw']['banned_per_kilo']}/千字）")
    print(f"  2. 连续排比段数 : {detail['parallel_streak']:>5.1f}/100"
          f"  （最长连排 {detail['raw']['max_parallel_run']} 段）")
    print(f"  3. 心理词占比   : {detail['psych_ratio']:>5.1f}/100"
          f"  （{detail['raw']['psych_hits']} 处 / {detail['raw']['psych_ratio']*100:.1f}% 句）")
    print(f"  4. 对话标签密度 : {detail['tag_density']:>5.1f}/100"
          f"  （{detail['raw']['tag_count']} 处，{detail['raw']['tag_per_kilo']}/千字）")
    print(f"  5. 平均段落句数 : {detail['para_sent_dev']:>5.1f}/100"
          f"  （平均 {detail['raw']['avg_para_sent']} 句/段，理想 1.5-4.5）")
    print(f"  6. 重复描写密度 : {detail['repeat_density']:>5.1f}/100"
          f"  （{detail['raw']['repeat_count']} 处）")
    print(f"  {'─'*44}")
    print(f"  加权总分       : {detail['total']:>5.1f}/100  [{level}]")
    print(f"  建议：{advice}")
    print(f"{sep}{sep}{sep}\n")
    return detail


def print_style_stats(text):
    """文风量化统计。优先使用 style_fingerprint 的六维逻辑，缺失时退回三维度。"""
    non_ws, _ = count_chars(text)
    if non_ws == 0:
        print("文风统计：文件为空")
        return
    if _HAS_SF:
        m = sf.compute_six_dimensions(text)
        pr = m["punct_rhythm"]
        sp = m["sentence_pattern"]
        print("文风统计（六维）：")
        print(f"  平均句长：{m['avg_sent_len']:.1f} 字")
        print(f"  对话占比：{m['dialogue_ratio']:.1f}%")
        print(f"  段落中位长度：{m['median_para_len']:.0f} 字（共 {len([p for p in text.splitlines() if p.strip()])} 段）")
        print(f"  标点节奏：？{pr['q']:.1f}% / ！{pr['e']:.1f}% / ……{pr['ellipsis']:.1f}%")
        print(f"  句式偏好：长短句交替比 {sp['alternation_ratio']:.2f}（短句 {sp['short_count']} / 长句 {sp['long_count']}）")
        if m["top_words"]:
            tw = "、".join(f"{w}({c})" for w, c in m["top_words"][:20])
            print(f"  高频词Top20：{tw}")
        return
    sents = [s for s in re.split(r"[。！？!?…]+", text) if s.strip()]
    avg_sent = non_ws / max(len(sents), 1)
    quotes = re.findall(r"「[^」]*」|“[^”]*”", text)
    dialogue = sum(len(re.sub(r"\s", "", q)) for q in quotes)
    paras = [len(re.sub(r"\s", "", p)) for p in text.splitlines() if p.strip()]
    median_para = statistics.median(paras) if paras else 0
    print(f"文风统计：平均句长 {avg_sent:.1f} 字 / 对话占比 {dialogue / non_ws * 100:.0f}% / "
          f"段落中位长度 {median_para:.0f} 字（共 {len(paras)} 段）")



def print_degradation_report(text, words, whitelist):
    """v3.1 --degradation 专项报告。"""
    hits = scan_degradation(text, words, whitelist)
    sep = "=" * 16
    print(f"\n{sep} 多维退化检测报告 v3.1 {sep}")
    if not hits:
        print("  未检测到退化模式（五维度全部通过）")
    else:
        print(f"  检测到 {len(hits)} 项退化：")
        for rule_id, label, evidence in hits:
            print(f"    [{rule_id}] {label}")
            print(f"        {evidence}")
    print(f"{sep}{sep}{sep}\n")
    return hits


def print_gate_report(text, lines, words, whitelist, non_ws, style_exemptions=None,
                      max_avg_para=52.0, plain_text=False):
    """输出 7 Gate + 扩充规则检测报告，返回 (统计字典)。"""
    banned_hits, toxic_hits = scan_lines(lines, words, whitelist, style_exemptions)
    gate_c_hits = scan_gate_c(lines)
    blocking_hits = scan_blocking_patterns(lines, style_exemptions)
    trailer_hits = scan_trailer(text)
    density_hits = scan_density(text, non_ws)
    structure_hits = scan_structure(text, max_avg_para=max_avg_para, plain_text=plain_text)
    para_tics_hits = scan_paragraph_tics(text)
    gate_f_hit, gate_f_phrases, ending_type, ending_preview = scan_gate_f(text)

    banned_blocking = [h for h in banned_hits if h[3] == "blocking"]
    banned_advisory = [h for h in banned_hits if h[3] == "advisory"]
    toxic_blocking = [h for h in toxic_hits if h[5] == "blocking"]
    toxic_advisory = [h for h in toxic_hits if h[5] == "advisory"]

    sep = "=" * 16
    print(f"\n{sep} 7 Gate 检测报告（叙述/对话分域 · blocking/advisory 分级）{sep}")

    # Gate A
    print("\n【Gate A 禁用词】")
    if whitelist:
        print(f"  白名单：已加载 {len(whitelist)} 词")
    if banned_hits:
        print(f"  命中 {len(banned_hits)} 处（叙述 {len(banned_blocking)} blocking / 对话 {len(banned_advisory)} advisory）：")
        for lineno, word, line, sev in banned_hits:
            preview = line if len(line) <= 60 else line[:57] + "..."
            print(f"    第{lineno}行 [{sev}] {word}")
            print(f"        {preview}")
    else:
        print("  命中 0 处")

    # Gate B
    print("\n【Gate B 毒句式】")
    if toxic_hits:
        print(f"  命中 {len(toxic_hits)} 处（叙述 {len(toxic_blocking)} blocking / 对话 {len(toxic_advisory)} advisory）：")
        for lineno, rule_id, label, match, line, sev in toxic_hits:
            preview = line if len(line) <= 60 else line[:57] + "..."
            print(f"    第{lineno}行 [{sev}] {label}：{match}")
            print(f"        {preview}")
    else:
        print("  命中 0 处")

    # Gate C
    print("\n【Gate C 心理告知】（叙述域机器候选，需人工确认）")
    if gate_c_hits:
        print(f"  候选 {len(gate_c_hits)} 处：")
        for lineno, label, match, line in gate_c_hits:
            preview = line if len(line) <= 60 else line[:57] + "..."
            print(f"    第{lineno}行 [{label}] {match}")
            print(f"        {preview}")
    else:
        print("  候选 0 处")

    # Gate G + 工程词 + 拒绝语
    print("\n【Gate G 解释腔 / 工程词泄漏 / 拒绝语】（blocking）")
    if blocking_hits:
        print(f"  命中 {len(blocking_hits)} 处：")
        for lineno, rule_id, label, match, line in blocking_hits:
            preview = line if len(line) <= 60 else line[:57] + "..."
            print(f"    第{lineno}行 [{label}] {match}")
            print(f"        {preview}")
    else:
        print("  命中 0 处")

    # 文末窗口
    print("\n【预告式收尾 / 章尾状态总结】（文末窗口 blocking）")
    if trailer_hits:
        for label, match in trailer_hits:
            print(f"    [{label}] {match}")
    else:
        print("  命中 0 处")

    # Gate F
    print("\n【Gate F 结尾升华】")
    print(f"  末段类型：{ending_type}")
    if ending_preview:
        print(f"  末段预览：{ending_preview}")
    if gate_f_hit:
        print(f"  [WARN] 末段含总结性语句：{'、'.join(gate_f_phrases)}")
        if ending_type == "感慨/总结":
            print("  → 建议改为动作/场景收尾，删掉总结性语句")
    else:
        print("  末段未检出总结性语句")

    # 密度/结构 advisory
    print("\n【密度检测】（advisory，人工判断）")
    if density_hits:
        for rule_id, label, evidence in density_hits:
            print(f"    [advisory] {label}")
            print(f"        {evidence}")
    else:
        print("  未触发")
    print("\n【结构检测】（advisory，人工判断）")
    if structure_hits:
        for rule_id, label, evidence in structure_hits:
            print(f"    [advisory] {label}")
            print(f"        {evidence}")
    else:
        print("  未触发")

    # v3.0 段落级 AI 模式检测
    print("\n【段落级 AI 模式检测】（advisory，人工判断）")
    if para_tics_hits:
        for rule_id, label, evidence in para_tics_hits:
            print(f"    [advisory] {label}")
            print(f"        {evidence}")
    else:
        print("  未触发")

    # 退化检测
    degradation = []
    text_lines = text.splitlines()
    for w in words:
        cnt = sum(
            len(find_non_whitelisted_spans(w, line, whitelist))
            for line in text_lines
            if w in line
        )
        if cnt > 3:
            degradation.append((w, cnt))
    # v3.1 多维退化检测
    multi_degradation = scan_degradation(text, words, whitelist)
    print(f"\n{sep} 退化检测总结 {sep}")
    if degradation:
        degradation.sort(key=lambda x: -x[1])
        print(f"  出现 >3 次的禁用词（共 {len(degradation)} 个）：")
        for w, c in degradation:
            print(f"    [WARN] {w}：{c} 次（疑似 AI 反复使用同一词）")
    else:
        print("  无禁用词出现 >3 次")
    if multi_degradation:
        print(f"\n  多维退化检测（v3.1，共 {len(multi_degradation)} 项）：")
        for rule_id, label, evidence in multi_degradation:
            print(f"    [{rule_id}] {label}")
            print(f"        {evidence}")

    # 量化打分
    n_blocking = (len(banned_blocking) + len(toxic_blocking) + len(blocking_hits)
                  + len(trailer_hits))
    n_advisory = (len(banned_advisory) + len(toxic_advisory) + len(gate_c_hits)
                  + len(density_hits) + len(structure_hits) + len(para_tics_hits))
    kilo = non_ws / 1000.0
    weighted = (len(banned_blocking) * 2 + len(toxic_blocking) * 3
                + len(blocking_hits) * 3 + len(trailer_hits) * 3
                + n_advisory * 1)
    per_kilo = weighted / kilo if kilo > 0 else 0.0
    ai_score = min(100.0, per_kilo)
    low_threshold = AI_SCORE_THRESHOLDS.get("low", 20)
    med_threshold = AI_SCORE_THRESHOLDS.get("medium", 40)
    level = "轻度" if ai_score < low_threshold else ("中度" if ai_score < med_threshold else "重度")
    print(f"\n{sep} 量化打分 {sep}")
    print(f"  blocking 命中 {n_blocking} 处 / advisory 命中 {n_advisory + len(multi_degradation)} 处"
          f"（其中退化检测 {len(multi_degradation)} 处）")
    print(f"  加权 {weighted} / {kilo:.1f} 千字 → AI 味分数 {ai_score:.1f}/100（{level}）")
    print(f"  （0-{low_threshold} 轻度，{low_threshold}-{med_threshold} 中度，>{med_threshold} 重度）")
    print(f"{sep}{sep}{sep}\n")

    return {
        "banned_blocking": len(banned_blocking),
        "banned_advisory": len(banned_advisory),
        "toxic_blocking": len(toxic_blocking),
        "toxic_advisory": len(toxic_advisory),
        "gate_c": len(gate_c_hits),
        "gate_g_meta_refusal": len(blocking_hits),
        "trailer": len(trailer_hits),
        "density_advisory": len(density_hits),
        "structure_advisory": len(structure_hits),
        "para_tics_advisory": len(para_tics_hits),
        "gate_f": 1 if gate_f_hit else 0,
        "degradation_advisory": len(multi_degradation),
        "blocking": n_blocking,
        "advisory": n_advisory + len(multi_degradation),
        "ai_score": round(ai_score, 1),
    }



def print_ai_pattern_report(text, lines=None, words=None, whitelist=None, style_exemptions=None):
    """v3.2 输出20种AI模式检测报告。"""
    if lines is None:
        lines = text.splitlines()
    hits = scan_ai_patterns(text, lines, words, whitelist, style_exemptions)

    print(f"\n{'='*60}")
    print(f"  AI模式检测报告（20种模式整合扫描）")
    print(f"{'='*60}")

    if not hits:
        print("  ✓ 未检测到AI写作模式")
        print(f"{'='*60}")
        return {"total": 0, "blocking": 0, "advisory": 0}

    blocking = [h for h in hits if h[3] == "blocking"]
    advisory = [h for h in hits if h[3] == "advisory"]

    print(f"\n  命中统计：{len(hits)} 项（blocking {len(blocking)} / advisory {len(advisory)}）")
    print(f"  {'─'*56}")

    for h in hits:
        rule_id, label, evidence, severity = h
        icon = "✗" if severity == "blocking" else "△"
        print(f"  {icon} [{rule_id}] {label}")
        if evidence:
            print(f"      → {evidence}")

    print(f"{'='*60}")

    return {
        "total": len(hits),
        "blocking": len(blocking),
        "advisory": len(advisory),
    }
