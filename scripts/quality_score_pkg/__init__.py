"""quality_score_pkg — modularized internals for quality_score.py."""

from .constants import *
from .utils import (
    clamp_score, count_chars, extract_dialogue, get_grade, load_json,
    observation_boundary, read_text, split_paragraphs, split_sentences,
    statistical_issue,
)
from .scorers_style import (
    parse_style_anchor, score_ai_control, score_rhythm, score_style_consistency,
)
from .scorers_content import (
    check_opening_hook_density, score_dialogue, score_emotional_impact,
    score_readability, score_structure,
)
from .reporting import (
    analyze_trend, format_markdown_report, format_trend_markdown, score_chapter,
)

__all__ = ['AI_HIGH_FREQ_WORDS', 'AI_TOXIC_PATTERNS', 'DEFAULT_THRESHOLD', 'DIMENSIONS', 'EMOTION_LIMITATIONS', 'ENGINEERING_WORDS', 'GRADE_THRESHOLDS', 'OPENING_CONFLICT_RE', 'OPENING_HOOK_WINDOW', 'SCORE_DIR', 'SCORE_LIMITATIONS', 'SCORE_SCOPE', 'VERSION', 'clamp_score', 'count_chars', 'extract_dialogue', 'get_grade', 'load_json', 'observation_boundary', 'read_text', 'split_paragraphs', 'split_sentences', 'statistical_issue', 'parse_style_anchor', 'score_ai_control', 'score_rhythm', 'score_style_consistency', 'check_opening_hook_density', 'score_dialogue', 'score_emotional_impact', 'score_readability', 'score_structure', 'analyze_trend', 'format_markdown_report', 'format_trend_markdown', 'score_chapter']
