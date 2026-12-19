# -*- coding: utf-8 -*-
"""selector.py — 动态上下文选取核心引擎（含事务锁保护与预算分配）。"""

import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .constants import (
    BUDGET_RATIOS,
    COMPRESS_THRESHOLD,
    DEFAULT_MAX_CHARS,
    DEFAULT_RECENT_CHAPTERS,
    STAGE_LABELS,
    VERSION,
)
from .entities import (
    _has_character_state,
    _select_character_card,
    _select_timeline_rows,
    _summary_is_reliable,
    _tracking_selection,
    extract_mentioned_characters,
)
from .io_verify import (
    _ContextReader,
    _package_sha256,
    _safe_source_path,
    count_chars,
    read_file_safe,
    truncate_text,
)
from .report import _render_brief_context
from .stage import (
    determine_stage,
    extract_milestone_content,
    get_dynamic_budget_ratios,
)
from .summaries import (
    compress_summaries,
    get_recent_summaries,
    parse_chapter_summaries,
)

def _required_context(book_dir: Path, chapter: int, reader=None):
    """Never compress away facts required to write safely. Ambiguity is reported."""
    components, missing = {}, []
    read = reader or read_file_safe

    def add(name, path, content=None):
        text = read(path) if content is None else content
        if not text.strip():
            missing.append(path.relative_to(book_dir).as_posix())
            return
        components[name] = {"source": path.relative_to(book_dir).as_posix(),
                            "content": text, "chars": count_chars(text), "required": True}

    outline = book_dir / "大纲" / f"章纲_第{chapter:03d}章.md"
    if not outline.exists():
        outline = book_dir / "大纲" / f"章纲_第{chapter}章.md"
    add("chapter_brief", outline)
    mentioned = extract_mentioned_characters(
        components.get("chapter_brief", {}).get("content", ""), book_dir)
    state_path = book_dir / "追踪/角色状态.md"
    state = read(state_path)
    missing.extend("追踪/角色状态.md#" + name for name in mentioned
                   if not _has_character_state(state, name))
    # Only omit confidently identified inactive-person sections. Shared sections,
    # tables and unknown headings may contain required facts, so preserve them.
    known_names = {path.stem for path in (book_dir / "设定/角色").glob("*.md")}
    sections = re.split(r"(?=^#{1,2}[ \t]+)", state, flags=re.MULTILINE)
    if mentioned:
        kept = []
        for section in sections:
            heading = re.match(r"^##[ \t]+([^\n]+)", section)
            identity = heading.group(1).strip(" *`\r") if heading else None
            if identity not in known_names or identity in mentioned:
                kept.append(section)
        state = "".join(kept)
    add("character_state", state_path, state)
    foreshadow_path = book_dir / "追踪/伏笔台账.md"
    timeline_path = book_dir / "追踪/时间线.md"
    for kind, path in (("foreshadowing", foreshadow_path), ("timeline", timeline_path)):
        raw = read(path)
        selection = _tracking_selection(raw, kind)
        if kind == "timeline" and raw.strip():
            trimmed, rows = _select_timeline_rows(
                selection["content"], chapter, components.get("chapter_brief", {}).get("content", ""))
            if rows["omitted"]:
                selection["omitted_chars"] += count_chars(selection["content"]) - count_chars(trimmed)
                selection["selected_chars"] = count_chars(trimmed)
                selection["mode"] += "+recent_rows"
                selection["content"] = trimmed
            selection["rows"] = rows
        add(kind, path, selection.pop("content") if raw.strip() else "")
        if kind in components:
            components[kind]["selection"] = selection
    if chapter > 1:
        previous = [s for s in parse_chapter_summaries(book_dir, reader=reader) if s["chapter"] == chapter - 1]
        if len(previous) == 1 and _summary_is_reliable(previous[0]["raw"]):
            add("previous_chapter", book_dir / "追踪/章节摘要.md", previous[0]["raw"])
        else:
            candidates = [p for p in (book_dir / "正文").glob("*.md")
                          if re.match(r"第0*{}章(?:[_\s.]|$)".format(chapter - 1), p.name)]
            if len(candidates) == 1:
                add("previous_chapter", candidates[0])
            else:
                missing.append("上一章正文或可靠摘要: 第{}章".format(chapter - 1))
    cards, state_only = [], []
    for name in mentioned:
        relative = "设定/角色/" + name + ".md"
        if any(c in name for c in "/\\"):
            missing.append(relative)
            continue
        try:
            card_path = _safe_source_path(book_dir, relative)
        except (OSError, ValueError):
            missing.append(relative)
            continue
        content = read(card_path)
        if not content.strip():
            # Only a proven missing file qualifies. Existing empty, unsafe or
            # unreadable cards must not silently lose their hard constraints.
            if (isinstance(read, _ContextReader)
                    and read.omitted.get(relative, {}).get("reason") == "missing"
                    and _has_character_state(state, name)):
                state_only.append({"name": name, "missing_card": relative,
                                   "source": "追踪/角色状态.md"})
            else:
                missing.append(relative)
            continue
        card = _select_character_card(content)
        card.update(name=name, source=relative, chars=count_chars(card["content"]), required=True)
        cards.append(card)
    components["character_cards"] = {"count": len(cards), "chars": sum(card["chars"] for card in cards),
                                     "characters": cards, "state_only": state_only, "required": True}
    return components, missing


def _transaction_blocked_context(book_dir, target_chapter, max_chars, stage, recovery):
    blocked = {
        "version": VERSION, "book_dir": str(book_dir), "target_chapter": target_chapter,
        "max_chars": max_chars, "stage": stage or "unknown",
        "budget_ratios_used": get_dynamic_budget_ratios(stage) if stage else dict(BUDGET_RATIOS),
        "components": {}, "ready": False, "missing_required": [], "required_chars": 0,
        "errors": ["transaction_incomplete"], "recovery_command": recovery,
        "total_chars": 0, "budget_used": 0, "brief_chars": 0,
        "source_manifest": [], "omitted_sources": [],
    }
    blocked["package_sha256"] = _package_sha256(blocked)
    blocked["brief_chars"] = count_chars(_render_brief_context(blocked))
    blocked["package_sha256"] = _package_sha256(blocked)
    return blocked


def select_context(book_dir: Path, target_chapter: int, max_chars: int = DEFAULT_MAX_CHARS,
                   stage: Optional[str] = None) -> Dict[str, Any]:
    """Read one coherent canonical snapshot under the shared transaction lock."""
    if target_chapter < 1 or max_chars < 1:
        raise ValueError("chapter and max_chars must be positive")
    book_dir = Path(book_dir).absolute()
    from chapter_transaction import TransactionError, recovery_command
    from common import canonical_read_lock
    try:
        with canonical_read_lock(book_dir):
            return _select_context_unlocked(book_dir, target_chapter, max_chars, stage)
    except (TransactionError, OSError):
        return _transaction_blocked_context(
            book_dir, target_chapter, max_chars, stage, recovery_command(book_dir))


def _select_context_unlocked(book_dir: Path, target_chapter: int, max_chars: int,
                             stage: Optional[str]) -> Dict[str, Any]:
    """为目标章节选取最小必读上下文。

    v1.1 增强：
      - 新增 stage 参数，若为 None 则自动判定当前阶段
      - 根据阶段使用动态预算比例
      - finale 阶段额外加载终局储备（milestone 组件）
      - 返回结果中包含 stage 和 budget_ratios_used 字段

    Args:
        book_dir: 书籍工程目录。
        target_chapter: 目标章节号。
        max_chars: 上下文预算上限（字符数）。
        stage: 阶段名，None 表示自动判定。

    Returns:
        上下文包字典。
    """

    reader = _ContextReader(book_dir)
    _cm_mod = sys.modules.get("context_manager")
    _req_fn = getattr(_cm_mod, "_required_context", _required_context) if _cm_mod is not None else _required_context
    required, missing = _req_fn(book_dir, target_chapter, reader=reader)
    required_chars = sum(c["chars"] for c in required.values())
    # v1.1: 自动判定阶段
    if stage is None:
        stage = determine_stage(book_dir, target_chapter, reader=reader)

    # v1.1: 按阶段获取动态预算比例
    budget_ratios_used = get_dynamic_budget_ratios(stage)

    context = {
        "version": VERSION,
        "book_dir": str(book_dir),
        "target_chapter": target_chapter,
        "max_chars": max_chars,
        "stage": stage,                        # v1.1 新增
        "budget_ratios_used": budget_ratios_used,  # v1.1 新增
        "components": dict(required),
        "ready": not missing and required_chars <= max_chars,
        "missing_required": missing,
        "required_chars": required_chars,
        "errors": (["required_context_missing"] if missing else []) + (
            ["required_context_over_budget"] if required_chars > max_chars else []),
        "total_chars": 0,
        "budget_used": 0,
    }

    remaining = max(0, max_chars - required_chars) if context["ready"] else 0
    optional_ratios = {k: v for k, v in budget_ratios_used.items() if k not in required}
    ratio_sum = sum(optional_ratios.values()) or 1
    budget = {k: int(remaining * v / ratio_sum) for k, v in optional_ratios.items()}

    # 3. 近章摘要
    summary_file = book_dir / "追踪/章节摘要.md"
    all_summaries = (parse_chapter_summaries(book_dir, reader=reader)
                     if reader.optional(summary_file, budget.get("recent_summaries", 0)) else [])
    recent = get_recent_summaries(all_summaries, target_chapter, DEFAULT_RECENT_CHAPTERS)

    recent_budget = budget.get("recent_summaries", 0)
    recent_chars = 0
    recent_content = []
    included_chapters = []
    for ch in recent:
        separator_chars = 3 if recent_content else 0
        available = recent_budget - recent_chars - separator_chars
        if available <= 0:
            break
        selected = truncate_text(ch["raw"], available)
        if not selected.strip():
            break
        recent_content.append(selected)
        included_chapters.append(ch["chapter"])
        recent_chars += separator_chars + count_chars(selected)
        if selected != ch["raw"]:
            break

    recent_text = "\n---\n".join(recent_content)

    context["components"]["recent_summaries"] = {
        "count": len(included_chapters),
        "chars": count_chars(recent_text),
        "chapters": included_chapters,
        "content": recent_text,
    }

    # 5. 节奏配额
    rhythm_file = book_dir / "追踪" / "节奏配额.md"
    if reader.optional(rhythm_file, budget.get("rhythm_quota", 0)):
        rhythm_content = reader(rhythm_file)
        # 只取最近几章的配额记录
        rhythm_lines = rhythm_content.split("\n")
        recent_rhythm = []
        for line in rhythm_lines:
            if re.search(r"第\d+章", line):
                recent_rhythm.append(line)
        recent_rhythm_text = "\n".join(recent_rhythm[-10:])
        recent_rhythm_text = truncate_text(recent_rhythm_text, budget["rhythm_quota"])
        context["components"]["rhythm_quota"] = {
            "source": "节奏配额.md",
            "chars": count_chars(recent_rhythm_text),
            "content": recent_rhythm_text,
        }

    # 6. 大纲锚点（如果有 outline_anchors.json）
    anchor_file = book_dir / "大纲" / "outline_anchors.json"
    if reader.optional(anchor_file, budget.get("outline_anchor", 0)):
        try:
            anchor_data = json.loads(reader(anchor_file))
            anchor_text = json.dumps(anchor_data, ensure_ascii=False, indent=2)
            anchor_text = truncate_text(anchor_text, budget["outline_anchor"])
            context["components"]["outline_anchor"] = {
                "source": "outline_anchors.json",
                "chars": count_chars(anchor_text),
                "content": anchor_text,
            }
        except json.JSONDecodeError:
            pass

    # 7. 文风锚
    style_file = book_dir / "设定" / "文风锚.md"
    if reader.optional(style_file, budget.get("style_anchor", 0)):
        style_content = reader(style_file)
        style_content = truncate_text(style_content, budget["style_anchor"])
        context["components"]["style_anchor"] = {
            "source": "文风锚.md",
            "chars": count_chars(style_content),
            "content": style_content,
        }

    # 8. 实体上下文（BM25检索结果，如果有）
    entity_index_file = book_dir / "追踪" / "entity_index.json"
    if reader.optional(entity_index_file, budget.get("entity_context", 0)):
        try:
            entity_data = json.loads(reader(entity_index_file))
            # 以待写章章纲中的实体为查询，召回其历史出现章；待写章本身尚未入索引。
            chapter_brief = context["components"].get("chapter_brief", {}).get("content", "")
            index_entries = entity_data.get("entities", entity_data) if isinstance(entity_data, dict) else {}
            relevant = {}
            for entity, chapters in index_entries.items():
                if not isinstance(entity, str) or entity not in chapter_brief or not isinstance(chapters, list):
                    continue
                historical = [ch for ch in chapters if isinstance(ch, int) and ch < target_chapter]
                if historical:
                    relevant[entity] = historical[-5:]
            entity_text = json.dumps(relevant, ensure_ascii=False, indent=2)
            entity_text = truncate_text(entity_text, budget["entity_context"])
            context["components"]["entity_context"] = {
                "source": "entity_index.json",
                "chars": count_chars(entity_text),
                "content": entity_text,
            }
        except (json.JSONDecodeError, TypeError):
            pass

    # 8.6 世界观关键设定（v7.0 新增）
    world_file = book_dir / "设定" / "世界观.md"
    if reader.optional(world_file, budget.get("world_setting", 0)):
        world_content = reader(world_file)
        world_content = truncate_text(world_content, budget["world_setting"])
        context["components"]["world_setting"] = {
            "source": "世界观.md",
            "chars": count_chars(world_content),
            "content": world_content,
        }

    # 9. 里程碑（v1.1 新增：finale 阶段加载终局储备）
    if stage == "finale" and "milestone" in budget:
        milestone_budget = budget["milestone"]
        milestone_text = (extract_milestone_content(book_dir, reader=reader)
                          if reader.optional(book_dir / "大纲/总纲.md", milestone_budget) else "")
        if milestone_text:
            milestone_text = truncate_text(milestone_text, milestone_budget)
            context["components"]["milestone"] = {
                "source": "总纲.md（终局储备）",
                "chars": count_chars(milestone_text),
                "content": milestone_text,
            }

    # Brief 是实际注入写作模型的载荷。若固定标签使其超限，先缩减可选组件；
    # required 内容保持逐字不变，仍超限则明确阻断。
    brief = _render_brief_context(context)
    overflow = count_chars(brief) - max_chars
    if overflow > 0 and context["ready"]:
        for name in reversed(list(context["components"])):
            component = context["components"][name]
            if component.get("required") or name == "character_cards":
                continue
            content = component.get("content", "")
            if not content:
                continue
            keep = max(0, count_chars(content) - overflow)
            component["content"] = truncate_text(content, keep, suffix="")
            component["chars"] = count_chars(component["content"])
            brief = _render_brief_context(context)
            overflow = count_chars(brief) - max_chars
            if overflow <= 0:
                break
    brief = _render_brief_context(context)
    context["brief_chars"] = count_chars(brief)
    if context["ready"] and context["brief_chars"] > max_chars:
        context["ready"] = False
        if "required_context_over_budget" not in context["errors"]:
            context["errors"].append("required_context_over_budget")

    # 计算组件内容字数（保留既有 total_chars 语义）。
    total = sum(comp.get("chars", 0) for comp in context["components"].values())
    context["total_chars"] = total
    context["budget_used"] = round(total / max_chars * 100, 1) if max_chars > 0 else 0

    for component in required.values():
        paths = [component["source"]] if "source" in component else [
            card["source"] for card in component.get("characters", [])]
        for path in paths:
            if path in reader.sources:
                reader.sources[path]["required"] = True
    context["source_manifest"] = list(reader.sources.values())
    context["omitted_sources"] = list(reader.omitted.values())
    context["selection_receipt"] = {
        "required_chars": required_chars, "budget_chars": max_chars,
        "brief_chars": context["brief_chars"], "semantic_review": "not_run",
        "tracking": {kind: required[kind]["selection"] for kind in
                     ("foreshadowing", "timeline") if kind in required},
    }
    context["package_sha256"] = _package_sha256(context)

    return context
