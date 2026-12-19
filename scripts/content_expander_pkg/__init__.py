# -*- coding: utf-8 -*-
"""content_expander_pkg — 智能内容扩充引擎 v2.0 模块化子包。"""

from .analyzers import (
    analyze_action_detail,
    analyze_dialogue_quality,
    analyze_foreshadowing,
    analyze_psychological_depth,
    analyze_scene_depth,
    analyze_synesthesia,
    analyze_transitions,
    analyze_worldbuilding,
)
from .constants import (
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
)
from .planner import (
    analyze_text,
    generate_expansion_plan,
    generate_suggestions,
)
from .priority import (
    calculate_priorities,
    check_conflict,
    infer_chapter_type,
    recommend_strategy_combo,
)
from .suggestions import (
    _describe_location,
    generate_concrete_suggestions,
)
from .text_utils import (
    calculate_dialogue_ratio,
    count_chars,
    count_chinese_chars,
    extract_dialogues,
    keyword_density,
    load_text,
    split_paragraphs,
)

__all__ = [
    # constants
    "VERSION",
    "QUOTE_PATTERN",
    "SCENE_KEYWORDS",
    "ACTION_KEYWORDS",
    "PSYCH_KEYWORDS",
    "TRANSITION_MARKERS",
    "WORLDBUILDING_KEYWORDS",
    "FORESHADOWING_KEYWORDS",
    "SENSE_KEYWORDS",
    "MIN_PARAGRAPH_LENGTH",
    "MIN_DIALOGUE_RATIO",
    "MAX_DIALOGUE_RATIO",
    "CHAPTER_TYPES",
    "STRATEGY_NAMES",
    "STRATEGY_CONFLICTS",
    "BASE_PRIORITY_BY_TYPE",
    "EXPANSION_EFFICIENCY",
    # text_utils
    "load_text",
    "split_paragraphs",
    "count_chars",
    "count_chinese_chars",
    "extract_dialogues",
    "calculate_dialogue_ratio",
    "keyword_density",
    # analyzers
    "analyze_scene_depth",
    "analyze_dialogue_quality",
    "analyze_psychological_depth",
    "analyze_action_detail",
    "analyze_transitions",
    "analyze_worldbuilding",
    "analyze_foreshadowing",
    "analyze_synesthesia",
    # priority
    "infer_chapter_type",
    "calculate_priorities",
    "check_conflict",
    "recommend_strategy_combo",
    # suggestions
    "generate_concrete_suggestions",
    "_describe_location",
    # planner
    "analyze_text",
    "generate_suggestions",
    "generate_expansion_plan",
]
