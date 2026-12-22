"""Foreshadow, conflict, and character-reveal cooldown checks."""

import os
import re

from .constants import CHAPTER_NUM_RE, FORESHADOW_RESOLVED, FORESHADOW_STATUS_UNRESOLVED, MINI_FORESHADOW_MAX_STARS
from .detectors import _detect_quick_resolution
from .utils import _read_file, get_location, strip_dialogue

def parse_foreshadow_ledger(text):
    """解析伏笔台账 Markdown 表格，返回伏笔列表。

    每个伏笔：{id, content, plant_chapter, status, resolve_chapter, importance}
    """
    foreshadows = []
    lines = text.splitlines()
    in_table = False
    header_skipped = False

    for line in lines:
        stripped = line.strip()
        # 识别表格行
        if stripped.startswith("|") and "编号" in stripped:
            in_table = True
            header_skipped = False
            continue
        if in_table and re.match(r"^\|[\s:—-]+\|", stripped):
            # 分隔行（|---| 或 |:---:| 等）
            header_skipped = True
            continue
        if in_table and header_skipped and stripped.startswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if len(cells) >= 5:
                fid = cells[0]
                content = cells[1] if len(cells) > 1 else ""
                plant_str = cells[2] if len(cells) > 2 else ""
                status = cells[3] if len(cells) > 3 else ""
                resolve_str = cells[4] if len(cells) > 4 else ""
                importance = cells[5] if len(cells) > 5 else ""

                # 提取埋设章节号
                plant_ch = 0
                m = re.search(r"(\d+)", plant_str)
                if m:
                    plant_ch = int(m.group(1))

                # 提取回收章节号
                resolve_ch = 0
                m = re.search(r"(\d+)", resolve_str)
                if m:
                    resolve_ch = int(m.group(1))

                # 计算重要程度星数
                stars = importance.count("★")

                foreshadows.append({
                    "id": fid,
                    "content": content,
                    "plant_chapter": plant_ch,
                    "status": status,
                    "resolve_chapter": resolve_ch,
                    "importance": importance,
                    "stars": stars,
                })
        elif in_table and not stripped.startswith("|") and stripped:
            # 遇到非表格行的标题或正文，退出表格解析
            if stripped.startswith("#") or stripped.startswith("---"):
                in_table = False

    return foreshadows


def check_foreshadow_cooldown(foreshadows, current_chapter, min_chapters=3):
    """检查伏笔冷却期：埋设后 3 章内就回收 → 违规（微型伏笔除外）。

    返回违规伏笔列表。
    """
    violations = []
    for f in foreshadows:
        if f["resolve_chapter"] == 0 or f["plant_chapter"] == 0:
            continue
        if "已回收" not in f["status"]:
            continue
        gap = f["resolve_chapter"] - f["plant_chapter"]
        # 微型伏笔（<=2星）豁免
        if f["stars"] <= MINI_FORESHADOW_MAX_STARS:
            continue
        if gap < min_chapters:
            violations.append({
                "id": f["id"],
                "content": f["content"],
                "plant_chapter": f["plant_chapter"],
                "resolve_chapter": f["resolve_chapter"],
                "gap": gap,
                "stars": f["stars"],
                "severity": "blocking" if gap <= 1 else "warn",
                "description": (f"伏笔 {f['id']} 埋设后仅 {gap} 章即回收（第{f['plant_chapter']}章→第{f['resolve_chapter']}章）"),
                "suggestion": f"重要伏笔至少 {min_chapters} 章后再回收，中间加推进/暗示层",
            })
    return violations


def parse_chapter_summaries(text):
    """解析章节摘要，返回章节列表。

    每个章节：{chapter, title, core_events, foreshadowing, hooks}
    """
    chapters = []
    current = None
    section = None

    for line in text.splitlines():
        # 章节标题
        m = re.match(r"^##\s*第\s*(\d+)\s*章[：:]\s*(.+)", line)
        if m:
            if current:
                chapters.append(current)
            current = {
                "chapter": int(m.group(1)),
                "title": m.group(2).strip(),
                "core_events": "",
                "foreshadowing": "",
                "hooks": "",
                "conflict_types": set(),
            }
            section = None
            continue

        if current is None:
            continue

        # 小节标题
        if line.startswith("### "):
            title = line[4:].strip()
            if "核心事件" in title:
                section = "core_events"
            elif "伏笔" in title:
                section = "foreshadowing"
            elif "爽点" in title or "钩子" in title:
                section = "hooks"
            else:
                section = None
            continue

        # 内容行
        if section and line.strip() and not line.startswith("#"):
            current[section] += line.strip() + "\n"

    if current:
        chapters.append(current)

    # 从核心事件中提取冲突类型关键词
    conflict_keywords = {
        "打脸": "face-slap",
        "战斗": "battle",
        "比试": "competition",
        "对峙": "confrontation",
        "羞辱": "humiliation",
        "阴谋": "conspiracy",
        "陷害": "frame-up",
        "复仇": "revenge",
        "揭秘": "revelation",
        "突破": "breakthrough",
    }
    for ch in chapters:
        for kw, ctype in conflict_keywords.items():
            if kw in ch["core_events"]:
                ch["conflict_types"].add(ctype)

    return chapters


def check_conflict_cooldown(chapters, current_chapter):
    """检查冲突类型冷却：同类冲突连续出现。

    返回违规列表。
    """
    violations = []
    if len(chapters) < 2:
        return violations

    # 找到当前章节
    current = None
    prev = None
    for ch in chapters:
        if ch["chapter"] == current_chapter:
            current = ch
        elif ch["chapter"] < current_chapter:
            prev = ch

    if not current or not prev:
        return violations

    # 检查上一章和本章是否有相同冲突类型
    common = current["conflict_types"] & prev["conflict_types"]
    if common:
        for ctype in common:
            violations.append({
                "type": "conflict_cooldown",
                "severity": "warn",
                "location": "全篇",
                "description": (f"冲突类型「{ctype}」在上一章（第{prev['chapter']}章）刚出现，本章（第{current['chapter']}章）又出现同类冲突"),
                "suggestion": "插入不同类型的事件调剂：羁绊深化/风土人情/势力经营等",
                "conflict_type": ctype,
                "prev_chapter": prev["chapter"],
                "current_chapter": current["chapter"],
            })

    return violations


def check_new_character_reveal(text):
    """检查新角色登场后立即揭示全部背景。

    返回问题列表。
    """
    issues = []
    narration = strip_dialogue(text)

    # 新角色登场标记
    new_char_markers = [
        "新登场", "第一次见到", "第一次出现", "陌生的",
        "从未见过", "不认识的",
    ]
    # 背景揭示标记
    reveal_markers = [
        "原来是", "身份是", "名叫", "名字叫",
        "背景是", "出身于", "来自",
        "他的身世", "她的身世",
    ]

    results = _detect_quick_resolution(text, new_char_markers, reveal_markers, window_chars=300)
    total_len = len(text)
    for setup_pos, setup_marker, resolve_pos, resolve_marker in results:
        location = get_location(setup_pos, total_len)
        issues.append({
            "type": "character_reveal",
            "severity": "warn",
            "location": location,
            "description": (f"新角色「{setup_marker}」后约{resolve_pos - setup_pos}字内即揭示背景（{resolve_marker}）"),
            "suggestion": "新角色背景分层次揭露：先露一面→给线索→慢慢拼出全貌",
        })
    return issues
