"""anti_resolution_pkg — modularized internals for anti_resolution_guard.py."""

from .constants import *
from .utils import (
    _ensure_utf8, _find_marker_positions, _read_file, count_chars_nonws,
    extract_chapter_number, get_location, split_paragraphs, strip_dialogue,
)
from .detectors import (
    _detect_quick_resolution, detect_all_resolutions, detect_conflict_resolution,
    detect_crisis_passed, detect_growth_spike, detect_relationship_settled,
    detect_secret_reveal, detect_suspense_resolve,
)
from .hooks import (
    check_hook_sufficiency, check_question_delta, count_questions,
    detect_hooks, get_end_window, hook_strength_level,
)
from .cooling import (
    check_conflict_cooldown, check_foreshadow_cooldown, check_new_character_reveal,
    parse_chapter_summaries, parse_foreshadow_ledger,
)
from .reporting import (
    check_volume_pacing_quota, generate_book_report, print_book_report,
    print_check_report, print_cooling_report, run_chapter_check, scan_book_directory,
)

__all__ = ['CHAPTER_NUM_RE', 'CONFLICT_RESOLVE_MARKERS', 'CONFLICT_SETUP_MARKERS', 'CRISIS_RESOLVE_MARKERS', 'CRISIS_SETUP_MARKERS', 'FORESHADOW_RESOLVED', 'FORESHADOW_STATUS_UNRESOLVED', 'GROWTH_TRIGGER_MARKERS', 'HOOK_WINDOW_CHARS', 'MEDIUM_HOOK_PATTERNS', 'MINI_FORESHADOW_MAX_STARS', 'QUICK_RESOLUTION_PARA_WINDOW', 'QUICK_RESOLUTION_WINDOW', 'QUOTE_RE', 'QUESTION_RESOLVE_MARKERS', 'QUESTION_SETUP_MARKERS', 'RELATIONSHIP_RESOLVE_MARKERS', 'RELATIONSHIP_SETUP_MARKERS', 'SECRET_REVEAL_MARKERS', 'SECRET_SETUP_MARKERS', 'STRONG_HOOK_PATTERNS', 'SUSPENSE_RESOLVE_MARKERS', 'SUSPENSE_SETUP_MARKERS', 'TYPE_LABELS', 'WEAK_HOOK_PATTERNS', '_ensure_utf8', '_find_marker_positions', '_read_file', 'count_chars_nonws', 'extract_chapter_number', 'get_location', 'split_paragraphs', 'strip_dialogue', '_detect_quick_resolution', 'detect_all_resolutions', 'detect_conflict_resolution', 'detect_crisis_passed', 'detect_growth_spike', 'detect_relationship_settled', 'detect_secret_reveal', 'detect_suspense_resolve', 'check_hook_sufficiency', 'check_question_delta', 'count_questions', 'detect_hooks', 'get_end_window', 'hook_strength_level', 'check_conflict_cooldown', 'check_foreshadow_cooldown', 'check_new_character_reveal', 'parse_chapter_summaries', 'parse_foreshadow_ledger', 'check_volume_pacing_quota', 'generate_book_report', 'print_book_report', 'print_check_report', 'print_cooling_report', 'run_chapter_check', 'scan_book_directory']
