# -*- coding: utf-8 -*-
"""context_pkg — 长篇上下文管理器 v1.1 模块化子包。"""

from .constants import (
    BUDGET_RATIOS,
    COMPRESS_THRESHOLD,
    CONTEXT_STAGES,
    DEFAULT_MAX_CHARS,
    DEFAULT_MAX_CONTEXT_CHARS,
    DEFAULT_RECENT_CHAPTERS,
    STAGE_LABELS,
    STAGE_STRATEGIES,
    TIMELINE_RECENT_CHAPTERS,
    VERSION,
    _CARD_FIELDS,
    _FALLBACK_CONTEXT_STAGES,
    _TIMELINE_EMPTY_CELLS,
    _TIMELINE_ROW_RE,
    _TIMELINE_SETTLED_RE,
)
from .entities import (
    _has_character_state,
    _has_state_value,
    _select_character_card,
    _select_timeline_rows,
    _summary_is_reliable,
    _tracking_selection,
    extract_active_foreshadows,
    extract_mentioned_characters,
    extract_relevant_timeline,
    inspect_tracking_state,
)
from .io_verify import (
    _ContextReader,
    _is_link_path,
    _package_sha256,
    _safe_source_path,
    count_chars,
    find_book_dir,
    read_file_safe,
    truncate_text,
    verify_context,
)
from .report import (
    _render_brief_context,
    generate_brief_context,
    generate_context_report,
)
from .selector import (
    _required_context,
    _select_context_unlocked,
    _transaction_blocked_context,
    select_context,
)
from .stage import (
    _estimate_total_chapters,
    determine_stage,
    extract_milestone_content,
    get_dynamic_budget_ratios,
)
from .summaries import (
    compress_summaries,
    get_recent_summaries,
    parse_chapter_summaries,
)

__all__ = [
    # constants
    "CONTEXT_STAGES",
    "DEFAULT_MAX_CONTEXT_CHARS",
    "DEFAULT_RECENT_CHAPTERS",
    "VERSION",
    "DEFAULT_MAX_CHARS",
    "BUDGET_RATIOS",
    "_FALLBACK_CONTEXT_STAGES",
    "STAGE_LABELS",
    "STAGE_STRATEGIES",
    "COMPRESS_THRESHOLD",
    "_CARD_FIELDS",
    "TIMELINE_RECENT_CHAPTERS",
    "_TIMELINE_ROW_RE",
    "_TIMELINE_SETTLED_RE",
    "_TIMELINE_EMPTY_CELLS",
    # stage
    "_estimate_total_chapters",
    "determine_stage",
    "get_dynamic_budget_ratios",
    "extract_milestone_content",
    # io_verify
    "find_book_dir",
    "read_file_safe",
    "_safe_source_path",
    "_is_link_path",
    "_ContextReader",
    "_package_sha256",
    "verify_context",
    "count_chars",
    "truncate_text",
    # summaries
    "parse_chapter_summaries",
    "get_recent_summaries",
    "compress_summaries",
    # entities
    "_has_state_value",
    "_has_character_state",
    "_select_character_card",
    "_summary_is_reliable",
    "extract_mentioned_characters",
    "_tracking_selection",
    "_select_timeline_rows",
    "extract_active_foreshadows",
    "extract_relevant_timeline",
    "inspect_tracking_state",
    # selector
    "_required_context",
    "_transaction_blocked_context",
    "select_context",
    "_select_context_unlocked",
    # report
    "_render_brief_context",
    "generate_context_report",
    "generate_brief_context",
]
