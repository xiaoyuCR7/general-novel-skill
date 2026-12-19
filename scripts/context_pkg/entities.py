# -*- coding: utf-8 -*-
"""entities.py — 角色状态/档案筛选、追踪表裁剪、伏笔与时间线提取。"""

import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from common import SUMMARY_FIELD_NAMES, extract_summary_fields

from .constants import (
    TIMELINE_RECENT_CHAPTERS,
    _CARD_FIELDS,
    _TIMELINE_EMPTY_CELLS,
    _TIMELINE_ROW_RE,
    _TIMELINE_SETTLED_RE,
)
from .io_verify import _ContextReader, count_chars, read_file_safe
from .summaries import parse_chapter_summaries

# =========================================================
# 上下文选取
# =========================================================

def _has_state_value(text: str) -> bool:
    """Reject empty field labels, comments and explicit unfilled placeholders."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    placeholders = {"", "未知", "待填", "待补", "未填写", "暂无", "todo", "tbd", "n/a", "值"}
    for line in text.splitlines():
        if re.match(r"^\s*#{1,6}[ \t]+", line):
            continue
        if line.strip().startswith("|"):
            cells = line.strip().strip("|").split("|")
            if any(_has_state_value(cell) for cell in cells[1:]):
                return True
            continue
        value = re.split(r"[:：]", line, maxsplit=1)[-1].strip(" \t\r\n-*`_|。")
        if value.lower() not in placeholders:
            return True
    return False


def _has_character_state(text: str, name: str) -> bool:
    """Require an identity-bearing section/row, not a relationship mention."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    state_fields = {"当前状态", "当前身份", "当前能力", "关键关系", "状态变更记录", "关键认识与依据",
                    "位置", "伤势", "持有物", "目标", "行动", "能力", "关系", "知识边界", "身份", "物品", "限制"}
    def is_state_field(title):
        title = title.strip(" *`\r")
        # Recognizable property headings, including ordinary compound labels;
        # unknown person headings must not lend their facts to the parent.
        return title in state_fields or bool(re.fullmatch(
            r"(?:当前|最新|身体|生理|心理|本章|长期|短期|近期)?(?:状态|状况|情况|目标)", title))
    headings = list(re.finditer(r"^(#{1,6})[ \t]+([^\n]+)$", text, re.MULTILINE))
    for index, heading in enumerate(headings):
        if heading.group(2).strip(" *`\r") != name:
            continue
        end = next((other.start() for other in headings[index + 1:]
                    if len(other.group(1)) <= len(heading.group(1))
                    or not is_state_field(other.group(2))), len(text))
        if _has_state_value(text[heading.end():end]):
            return True
    for line in text.splitlines():
        cells = [cell.strip(" *`") for cell in line.strip().strip("|").split("|")]
        if len(cells) > 1 and cells[0] == name and any(_has_state_value(cell) for cell in cells[1:]):
            return True
        if (re.match(r"^\s*(?:[-*]\s+)?(?:\*\*)?" + re.escape(name)
                     + r"(?:\*\*)?\s*[:：]\s*\S", line) and _has_state_value(line)):
            return True
    return False


_CARD_FIELDS = re.compile(
    r"基本信息|身份|职业|姓名|年龄|性格|稳定事实|不变量|动机|目标|底线|恐惧|软肋|"
    r"知识|知情|声线|口癖|口头禅|语气|能力|关系|禁忌|原则|价值观")


def _select_character_card(content: str) -> Dict[str, Any]:
    """Keep semantic constraints whole; omit only explicitly optional safe blocks.

    Unknown sections are not assumed irrelevant. A table/field inside an optional
    section can still carry a constraint, so keep the entire section in that case.
    """
    lines = content.splitlines(keepends=True)
    headings = []
    semantic_lines = []
    for index, line in enumerate(lines):
        heading = re.match(r"^(#{1,6})[ \t]+(.+?)\s*$", line)
        if heading:
            headings.append((index, len(heading.group(1)), heading.group(2)))
            if _CARD_FIELDS.search(heading.group(2)):
                semantic_lines.append(index)
        elif line.lstrip().startswith("|"):
            if _CARD_FIELDS.search(line):
                semantic_lines.append(index)
        else:
            field = re.match(r"^\s*(?:[-*]\s*)?(?:\*\*)?([^:：\n]+?)(?:\*\*)?[:：]", line)
            if field and _CARD_FIELDS.search(field.group(1)):
                semantic_lines.append(index)
    keep = [True] * len(lines)
    omitted = []
    if semantic_lines:
        for position, (start, level, title) in enumerate(headings):
            if not keep[start] or not re.search(r"(?:可省略|可选|无关).*(?:履历|背景|参考)", title):
                continue
            end = next((i for i, other_level, _ in headings[position + 1:] if other_level <= level), len(lines))
            section = "".join(lines[start:end])
            if (any(start <= i < end for i in semantic_lines)
                    or re.search(r"绝不|不能|不得|必须|禁止|尚不知|只在", section)):
                continue
            keep[start:end] = [False] * (end - start)
            omitted.append({"heading": title, "start_line": start + 1, "end_line": end,
                            "reason": "explicit_optional_section"})
    spans, start = [], None
    for index, retained in enumerate(keep + [False]):
        if retained and start is None:
            start = index
        elif not retained and start is not None:
            spans.append({"start_line": start + 1, "end_line": index})
            start = None
    return {"content": "".join(line for line, retained in zip(lines, keep) if retained),
            "source_spans": spans, "omitted_sections": omitted,
            "selection": "semantic_sections" if semantic_lines else "full_unknown_format"}


def _summary_is_reliable(raw: str) -> bool:
    """Fail closed for an emitted seven-field summary whose fields are blank."""
    body = "\n".join((raw or "").splitlines()[1:]).strip()
    if not body:
        return False
    labels = "|".join(re.escape(name) for name in SUMMARY_FIELD_NAMES)
    if not re.search(r"^\s*(?:[-*]\s*)?(?:\*\*)?(?:" + labels
                     + r")(?:\*\*)?\s*[：:]", body, re.MULTILINE):
        return True  # Legacy prose remains a supported, explicit fallback.
    fields = extract_summary_fields(body)["summary_fields"]
    return all(str(fields.get(name, "")).strip() for name in SUMMARY_FIELD_NAMES)


def extract_mentioned_characters(chapter_content: str, book_dir: Path) -> List[str]:
    """从章纲内容中提取提及的角色名"""
    # 方法1：从设定/角色/ 目录获取所有角色名
    char_dir = book_dir / "设定" / "角色"
    known_chars = []
    if char_dir.exists():
        for f in char_dir.glob("*.md"):
            known_chars.append(f.stem)

    # 方法2：在章纲中搜索角色名
    mentioned = []
    for name in known_chars:
        if name in chapter_content:
            mentioned.append(name)

    # Explicit cast may contain new characters without cards. Never hide them
    # merely because one already registered character was found in the outline.
    cast_level = None
    for line in chapter_content.splitlines():
        heading = re.match(r"^(#{1,6})[ \t]+(.+)$", line)
        if heading:
            level = len(heading.group(1))
            if cast_level is not None and level <= cast_level:
                cast_level = None
            if heading.group(2).strip(" *`\r") in {"出场人物", "出场角色"}:
                cast_level = level
            continue
        labels = "出场人物|出场角色|人物|角色|出场"
        if cast_level is not None:
            labels += "|主要|次要"  # The shipped outline-chapter.md format.
        match = re.match(r"^\s*(?:[-*]\s*)?(?:\*\*)?(?:" + labels + r")"
                         r"(?:\*\*)?\s*[：:]\s*(.+)$", line)
        if match:
            # 括注是说明而不是人名的一部分；括注声明此人不在场（电话、回忆、提及等）
            # 或只是一次性龙套时，不强制要求人物卡或状态条目。
            names = []
            for name, note in re.findall(r"([^，,、;；（(]+)(?:[（(]([^）)]*)[）)])?", match.group(1)):
                if note and re.search(r"电话|语音|微信|短信|回忆|提及|照片|未出场|不出场|只闻其声|画外"
                                      r"|龙套|路人|无名|群演|一次性", note):
                    continue
                names.append(name.strip(" \t\r\n*`。.!！?？"))
            no_cast = {"无", "无人", "无出场人物", "不新增出场人物", "不新增人物",
                       "无新增人物", "无新增出场人物", "无其他人物", "无其他出场人物"}
            mentioned.extend(name for name in names if name and name not in no_cast)

    return list(dict.fromkeys(mentioned))


def _tracking_selection(content: str, kind: str) -> Dict[str, Any]:
    """Only omit explicitly archived sections; retain unknown siblings verbatim.

    Headings define lifecycle, never chapter numbers alone. A nested heading
    inherits its parent's classification unless it explicitly states otherwise.
    This is a layout diagnosis, not a claim that an archived fact is false.
    """
    lines = content.splitlines(keepends=True)
    active = (("🔴", "🟡", "🟢", "超期", "活跃", "长线", "未结", "未回收", "待回收")
              if kind == "foreshadowing" else ("当前", "锚点", "承诺", "约束", "待办", "未完成", "分支"))
    # Exact lifecycle labels, not lexical matches such as "历史真相" / "未归档".
    archive_labels = (("已回收", "归档", "已归档", "历史归档") if kind == "foreshadowing"
                      else ("历史记录", "历史归档", "归档", "已归档", "已完成", "已结束"))
    starts = [(i, re.match(r"^(#{1,6})[ \t]+(.+)", line)) for i, line in enumerate(lines)]
    starts = [(i, match) for i, match in starts if match]
    if not starts or starts[0][0] != 0:
        starts.insert(0, (0, None))
    sections, stack, recognized = [], [], False
    selected = []
    for pos, (start, match) in enumerate(starts):
        end = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
        level, title = (len(match.group(1)), match.group(2).strip()) if match else (0, "")
        while stack and stack[-1][0] >= level:
            stack.pop()
        parent_kind = stack[-1][1] if stack else "unknown"
        pending = bool(re.search(r"(?:未|待|尚未|尚待|不应|不要).{0,4}(?:归档|回收|完成|结束)|(?:归档|回收)前", title))
        clean_title = re.sub(r"^[✅\s]+", "", title).strip()
        explicit_archive = any(re.fullmatch(re.escape(label) + r"(?:\s*[（(][^）)]*[）)])?", clean_title)
                               for label in archive_labels)
        if pending or any(word in title for word in active):
            state, recognized = "active", True
        elif explicit_archive or title.strip() == "✅":
            state, recognized = "archived", True
        else:
            state = parent_kind
        stack.append((level, state))
        chunk = "".join(lines[start:end])
        structural = bool(match and not "".join(lines[start + 1:end]).strip())
        keep = state != "archived"
        reason = "explicit_archive" if not keep else (
            "active_constraint" if state == "active" else "heading" if structural else "unknown_preserved")
        sections.append({"heading": title, "start_line": start + 1, "end_line": end,
                         "selected": keep, "reason": reason, "chars": count_chars(chunk)})
        if keep:
            selected.append(chunk)
    chosen = "".join(selected).strip() if recognized else content
    if kind == "foreshadowing" and recognized and not any(
            line.strip() and not line.lstrip().startswith("#") for line in chosen.splitlines()):
        chosen = "# 活跃伏笔\n（无未结伏笔）"
    return {"content": chosen, "mode": "lifecycle_sections" if recognized else "legacy_preserved",
            "source_chars": count_chars(content), "selected_chars": count_chars(chosen),
            "omitted_chars": sum(s["chars"] for s in sections if not s["selected"]),
            "sections": sections,
            "next_action": "context_manager.py inspect-state：生成工程外整理候选，未知条目须人工核对",
            "manual_review_required": not recognized or any(s["reason"] == "unknown_preserved" for s in sections)}


def _select_timeline_rows(content: str, target_chapter: int, outline_text: str = ""):
    """按行裁剪时间线表：保留近章、未了结的约定、本章章纲以「第N章」点名的旧行。

    只处理模板格式的章节行（`| 第N章 | 故事内时间 | 事件 | 时间标记/约定 |`）；标题、锚点表、
    说明和任何认不出的文字原样保留。一行是否仍是硬约束看「约定」列，而不是看它有多旧：
    约定列非空且没有写明已了结的行永远保留。被省略的行仍在文件里，可按需检索。
    """
    lines = content.splitlines()
    cited = {int(n) for n in re.findall(r"第\s*(\d+)\s*章", outline_text or "")}
    kept, omitted, open_rows, cited_rows = [], [], 0, 0
    out, run = [], []

    def flush():
        if run:
            first, last = run[0], run[-1]
            span = "第{}章".format(first) if first == last else "第{}–{}章".format(first, last)
            out.append("（已省略{}共 {} 行已了结的历史时间行；需要时检索 追踪/时间线.md）".format(span, len(run)))
            run.clear()

    for line in lines:
        match = _TIMELINE_ROW_RE.match(line)
        if not match:
            flush()
            out.append(line)
            continue
        chapter = int(match.group(1))
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        promise = cells[3] if len(cells) > 3 else ""
        is_open = (promise not in _TIMELINE_EMPTY_CELLS and not _TIMELINE_SETTLED_RE.search(promise)
                   and re.split(r"[；;]", promise)[0].strip() not in ("闪回", "插叙", "时间回溯", "时间循环", "重生"))
        is_cited = chapter in cited
        if chapter >= target_chapter - TIMELINE_RECENT_CHAPTERS or is_open or is_cited:
            flush()
            out.append(line)
            kept.append(chapter)
            open_rows += bool(is_open and chapter < target_chapter - TIMELINE_RECENT_CHAPTERS)
            cited_rows += bool(is_cited and not is_open and chapter < target_chapter - TIMELINE_RECENT_CHAPTERS)
        else:
            run.append(chapter)
            omitted.append(chapter)
    flush()
    stats = {"kept": len(kept), "omitted": len(omitted), "recent_window": TIMELINE_RECENT_CHAPTERS,
             "kept_open_commitments": open_rows, "kept_cited_by_outline": cited_rows}
    return ("\n".join(out) if omitted else content), stats


def extract_active_foreshadows(foreshadow_content: str, target_chapter: int) -> str:
    """Lifecycle selection; unknown constraints are kept regardless of age."""
    return _tracking_selection(foreshadow_content, "foreshadowing")["content"]


def extract_relevant_timeline(timeline_content: str, target_chapter: int) -> str:
    """Preserve unknown state; an old chapter number is not proof of expiry."""
    return _tracking_selection(timeline_content, "timeline")["content"]


def inspect_tracking_state(book_dir: Path, chapter: int) -> Dict[str, Any]:
    """Read-only proposal with original content; no automatic semantic migration."""
    from common import canonical_read_lock
    if chapter < 1:
        raise ValueError("chapter must be positive")
    reader = _ContextReader(Path(book_dir))
    proposal = {"schema_version": 1, "chapter": chapter, "applied": False,
                "manual_review_required": True, "sources": {}}
    with canonical_read_lock(book_dir):
        for kind, relative in (("timeline", "追踪/时间线.md"), ("foreshadowing", "追踪/伏笔台账.md")):
            content = reader(Path(book_dir) / relative)
            if not content.strip():
                raise ValueError("required_context_missing: " + relative)
            selection = _tracking_selection(content, kind)
            selection.pop("content")
            proposal["sources"][kind] = dict(selection, original_content=content,
                                              source=reader.sources[relative])
    return proposal
