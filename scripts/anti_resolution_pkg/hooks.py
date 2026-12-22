"""Chapter-end hook and question-delta analyzers."""

import re

from .constants import (
    HOOK_WINDOW_CHARS, MEDIUM_HOOK_PATTERNS, QUESTION_RESOLVE_MARKERS,
    QUESTION_SETUP_MARKERS, STRONG_HOOK_PATTERNS, WEAK_HOOK_PATTERNS,
)
from .utils import strip_dialogue

def get_end_window(text, chars=HOOK_WINDOW_CHARS):
    """获取章末窗口文本。"""
    if len(text) <= chars:
        return text
    return text[-chars:]


def detect_hooks(text):
    """检测章末钩子，返回 (hooks列表，每个 hook 含 strength、pattern、desc。

    返回 {"strong": [...], "medium": [...], "weak": [...]}
    """
    tail = get_end_window(text)
    narration = strip_dialogue(tail)

    hooks = {"strong": [], "medium": [], "weak": []}

    for pat, desc in STRONG_HOOK_PATTERNS:
        for m in pat.finditer(narration):
            hooks["strong"].append({
                "strength": "强",
                "pattern": desc,
                "match": m.group(0),
                "position": len(text) - len(tail) + m.start(),
            })

    for pat, desc in MEDIUM_HOOK_PATTERNS:
        for m in pat.finditer(narration):
            hooks["medium"].append({
                "strength": "中",
                "pattern": desc,
                "match": m.group(0),
                "position": len(text) - len(tail) + m.start(),
            })

    for pat, desc in WEAK_HOOK_PATTERNS:
        for m in pat.finditer(narration):
            hooks["weak"].append({
                "strength": "弱",
                "pattern": desc,
                "match": m.group(0),
                "position": len(text) - len(tail) + m.start(),
            })

    return hooks


def hook_strength_level(hooks):
    """判断钩子强度等级：强/中/弱/无。"""
    if hooks["strong"]:
        return "强"
    elif hooks["medium"]:
        return "中"
    elif hooks["weak"]:
        return "弱"
    else:
        return "无"


def check_hook_sufficiency(text, min_strong_chain=2):
    """检查钩子充足度。

    返回 (has_hook, strength, issues)：
      has_hook: bool — 是否有至少 1 个钩子
      strength: str — 最强钩子等级
      issues: list — 问题列表
    """
    hooks = detect_hooks(text)
    strength = hook_strength_level(hooks)
    has_hook = strength != "无"
    issues = []

    if not has_hook:
        issues.append({
            "type": "hook_missing",
            "severity": "blocking",
            "location": "结尾",
            "description": "章末 500 字内未检测到任何钩子/悬念/疑问",
            "suggestion": "在章末加一个悬念：反问句、新人物出场、突发变故、预告下章事件",
        })

    return has_hook, strength, issues, hooks



def count_questions(text_part):
    """统计文本片段中的未解问题数量（基于关键词的近似估算）。

    返回问题标记数减去解决标记数。
    """
    narration = strip_dialogue(text_part)
    setup_count = sum(narration.count(m) for m in QUESTION_SETUP_MARKERS)
    resolve_count = sum(narration.count(m) for m in QUESTION_RESOLVE_MARKERS)
    # 粗略估算：问题数 = 建立数 - 解决数（下限为 0）
    return max(0, setup_count - resolve_count), setup_count, resolve_count


def check_question_delta(text, is_final_volume=False):
    """检查问题增量：结尾未解问题数应 >= 开头。

    返回 (delta, start_count, end_count, issues)
    """
    issues = []
    total_len = len(text)

    # 取开头 20% 和结尾 20% 作为对比窗口
    window_size = max(int(total_len * 0.2), 200)
    start_part = text[:window_size]
    end_part = text[-window_size:]

    start_q, start_setup, start_resolve = count_questions(start_part)
    end_q, end_setup, end_resolve = count_questions(end_part)
    delta = end_q - start_q

    if not is_final_volume and delta < 0 and end_q < start_q:
        issues.append({
            "type": "question_decrease",
            "severity": "warn",
            "location": "全篇",
            "description": (f"章末未解问题数（{end_q}）少于章初（{start_q}），问题净减少 {abs(delta)}"),
            "suggestion": "每解决 1 个问题，新增 1.5 个问题：解决旧矛盾的同时暴露新隐患",
        })

    return delta, start_q, end_q, issues
