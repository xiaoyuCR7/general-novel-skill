"""Quick-resolution detectors."""

import re

from .constants import (
    CONFLICT_RESOLVE_MARKERS, CONFLICT_SETUP_MARKERS,
    CRISIS_RESOLVE_MARKERS, CRISIS_SETUP_MARKERS,
    GROWTH_TRIGGER_MARKERS, QUICK_RESOLUTION_PARA_WINDOW,
    QUICK_RESOLUTION_WINDOW, RELATIONSHIP_RESOLVE_MARKERS,
    RELATIONSHIP_SETUP_MARKERS, SECRET_REVEAL_MARKERS,
    SECRET_SETUP_MARKERS, SUSPENSE_RESOLVE_MARKERS,
    SUSPENSE_SETUP_MARKERS,
)
from .utils import _find_marker_positions, count_chars_nonws, get_location, split_paragraphs, strip_dialogue

def _detect_quick_resolution(text, setup_markers, resolve_markers,
                            window_chars=QUICK_RESOLUTION_WINDOW):
    """检测速决模式：在 window_chars 字符内同时出现 setup 和 resolve 标记。

    返回 [(setup_pos, setup_marker, resolve_pos, resolve_marker)]
    """
    narration = strip_dialogue(text)
    setup_positions = _find_marker_positions(narration, setup_markers)
    resolve_positions = _find_marker_positions(narration, resolve_markers)

    if not setup_positions or not resolve_positions:
        return []

    results = []
    # 对每个 setup 标记，检查其后 window 内是否有 resolve 标记
    for setup_pos, setup_marker in setup_positions:
        for resolve_pos, resolve_marker in resolve_positions:
            if resolve_pos <= setup_pos:
                continue
            if resolve_pos - setup_pos <= window_chars:
                results.append((setup_pos, setup_marker, resolve_pos, resolve_marker))
                break  # 每个 setup 只记第一个快速解决
    return results


def detect_conflict_resolution(text):
    """检测冲突速决：冲突刚出现就被解决。

    返回 ResolutionIssue 列表。
    """
    issues = []
    results = _detect_quick_resolution(text, CONFLICT_SETUP_MARKERS, CONFLICT_RESOLVE_MARKERS)
    total_len = len(text)
    for setup_pos, setup_marker, resolve_pos, resolve_marker in results:
        location = get_location(setup_pos, total_len)
        # 上下文预览
        start = max(0, setup_pos - 20)
        end = min(len(text), resolve_pos + len(resolve_marker) + 20)
        context = text[start:end].replace("\n", " ")
        if len(context) > 80:
            context = context[:77] + "..."
        issues.append({
            "type": "conflict",
            "severity": "blocking",
            "location": location,
            "description": f"冲突标记「{setup_marker}」后约{resolve_pos - setup_pos}字内即被解决（{resolve_marker}）",
            "suggestion": "增加冲突升级过程：拉长对峙/铺垫至少 2-3 段，让对手多撑几章再打脸",
            "context": context,
            "setup_pos": setup_pos,
            "resolve_pos": resolve_pos,
        })
    return issues


def detect_secret_reveal(text):
    """检测秘密速揭：秘密刚埋下就被揭露。"""
    issues = []
    results = _detect_quick_resolution(text, SECRET_SETUP_MARKERS, SECRET_REVEAL_MARKERS)
    total_len = len(text)
    for setup_pos, setup_marker, resolve_pos, resolve_marker in results:
        location = get_location(setup_pos, total_len)
        start = max(0, setup_pos - 20)
        end = min(len(text), resolve_pos + len(resolve_marker) + 20)
        context = text[start:end].replace("\n", " ")
        if len(context) > 80:
            context = context[:77] + "..."
        issues.append({
            "type": "secret",
            "severity": "blocking",
            "location": location,
            "description": (f"秘密标记「{setup_marker}」后约{resolve_pos - setup_pos}字内即被揭露（{resolve_marker}）"),
            "suggestion": "延长秘密保质期：至少 3 章后再揭露，中间加暗示不加答案",
            "context": context,
            "setup_pos": setup_pos,
            "resolve_pos": resolve_pos,
        })
    return issues


def detect_suspense_resolve(text):
    """检测悬念速解：悬念刚抛出就给出答案。"""
    issues = []
    results = _detect_quick_resolution(text, SUSPENSE_SETUP_MARKERS, SUSPENSE_RESOLVE_MARKERS)
    total_len = len(text)
    for setup_pos, setup_marker, resolve_pos, resolve_marker in results:
        location = get_location(setup_pos, total_len)
        start = max(0, setup_pos - 20)
        end = min(len(text), resolve_pos + len(resolve_marker) + 20)
        context = text[start:end].replace("\n", " ")
        if len(context) > 80:
            context = context[:77] + "..."
        issues.append({
            "type": "suspense",
            "severity": "warn",
            "location": location,
            "description": (f"悬念标记「{setup_marker}」后约{resolve_pos - setup_pos}字内即被解答（{resolve_marker}）"),
            "suggestion": "保留悬念到下章：把答案挪到章末或延后揭示",
            "context": context,
            "setup_pos": setup_pos,
            "resolve_pos": resolve_pos,
        })
    return issues


def detect_crisis_passed(text):
    """检测危机速过：危机刚出现就轻松化解。"""
    issues = []
    results = _detect_quick_resolution(text, CRISIS_SETUP_MARKERS, CRISIS_RESOLVE_MARKERS)
    total_len = len(text)
    for setup_pos, setup_marker, resolve_pos, resolve_marker in results:
        location = get_location(setup_pos, total_len)
        start = max(0, setup_pos - 20)
        end = min(len(text), resolve_pos + len(resolve_marker) + 20)
        context = text[start:end].replace("\n", " ")
        if len(context) > 80:
            context = context[:77] + "..."
        issues.append({
            "type": "crisis",
            "severity": "blocking",
            "location": location,
            "description": (f"危机标记「{setup_marker}」后约{resolve_pos - setup_pos}字内即被化解（{resolve_marker}）"),
            "suggestion": "加重危机代价：不能虚惊一场/有惊无险要付出血肉代价",
            "context": context,
            "setup_pos": setup_pos,
            "resolve_pos": resolve_pos,
        })
    return issues


def detect_relationship_settled(text):
    """检测关系速定：人物关系刚建立就到最终状态。"""
    issues = []
    results = _detect_quick_resolution(text, RELATIONSHIP_SETUP_MARKERS, RELATIONSHIP_RESOLVE_MARKERS)
    total_len = len(text)
    for setup_pos, setup_marker, resolve_pos, resolve_marker in results:
        location = get_location(setup_pos, total_len)
        start = max(0, setup_pos - 20)
        end = min(len(text), resolve_pos + len(resolve_marker) + 20)
        context = text[start:end].replace("\n", " ")
        if len(context) > 80:
            context = context[:77] + "..."
        issues.append({
            "type": "relationship",
            "severity": "warn",
            "location": location,
            "description": (f"关系建立标记「{setup_marker}」后约{resolve_pos - setup_pos}字内即定终局（{resolve_marker}）"),
            "suggestion": "关系分阶段发展：初识→试探→信任→深交，至少跨 3 章",
            "context": context,
            "setup_pos": setup_pos,
            "resolve_pos": resolve_pos,
        })
    return issues


def detect_growth_spike(text):
    """检测成长速升：境界/实力提升太快，缺乏过程。

    判定逻辑：同章内出现多个成长关键词且前后缺少过程描写（修炼/战斗/感悟）。
    简化为关键词密度检测。
    """
    issues = []
    narration = strip_dialogue(text)

    # 统计成长触发词
    growth_hits = []
    for marker in GROWTH_TRIGGER_MARKERS:
        idx = 0
        while True:
            pos = narration.find(marker, idx)
            if pos == -1:
                break
            growth_hits.append((pos, marker))
            idx = pos + 1

    if len(growth_hits) >= 3:
        # 检查是否有过程描写（修炼、感悟、战斗等过程词
        process_markers = [
            "修炼", "打坐", "运功", "运转", "调息",
            "感悟", "领悟", "体会", "琢磨",
            "战斗", "激战", "交手", "对战",
            "日夜", "数月", "数日", "许久",
        ]
        process_count = sum(narration.count(m) for m in process_markers)
        if process_count < 2:
            total_len = len(text)
            first_pos = growth_hits[0][0]
            location = get_location(first_pos, total_len)
            issues.append({
                "type": "growth",
                "severity": "warn",
                "location": location,
                "description": (f"本章出现 {len(growth_hits)} 处成长/突破，但过程描写仅 {process_count} 处，提升太快"),
                "suggestion": "增加修炼/战斗/感悟过程：突破前铺垫，让成长有代价有过程",
                "context": f"成长标记：{'、'.join(h[1] for h in growth_hits[:5])}",
                "setup_pos": first_pos,
                "resolve_pos": growth_hits[-1][0],
            })
    return issues


def detect_all_resolutions(text):
    """运行全部 6 种速决模式检测。

    返回 ResolutionIssue 列表。
    """
    issues = []
    issues.extend(detect_conflict_resolution(text))
    issues.extend(detect_secret_reveal(text))
    issues.extend(detect_suspense_resolve(text))
    issues.extend(detect_crisis_passed(text))
    issues.extend(detect_relationship_settled(text))
    issues.extend(detect_growth_spike(text))
    return issues
