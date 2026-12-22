#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for hooks/rules deduplication and same-line multi-hit scanning."""

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import hooks
from text_checks import rules, scanners


class TestRuleDedupAndMultiHit(unittest.TestCase):
    def test_hooks_reuses_shared_toxic_patterns(self):
        expected_ids = {
            "not-is-comparison",
            "no-only",
            "negation-parade",
            "reverse-not-is",
            "voice-contrast",
        }
        shared_by_id = {rid: (pat, label) for pat, rid, label in rules.TOXIC_PATTERNS}
        hook_ids = {rid for _, rid, _ in hooks.QUICK_TOXIC_PATTERNS}
        self.assertEqual(hook_ids, expected_ids)
        for pat, rid, label in hooks.QUICK_TOXIC_PATTERNS:
            shared_pat, shared_label = shared_by_id[rid]
            self.assertIs(pat, shared_pat)
            self.assertEqual(label, shared_label)

    def test_same_line_multiple_toxic_hits_all_reported(self):
        line = "这不是刀，而是剑。那不是风，而是雨。"
        _, toxic_hits = scanners.scan_lines([line], [])
        not_is = [h for h in toxic_hits if h[1] == "not-is-comparison"]
        self.assertEqual(len(not_is), 2, toxic_hits)

    def test_same_line_narration_and_dialogue_hits_distinguished(self):
        line = "这不是刀，而是剑。“这不是风，而是雨。”"
        _, toxic_hits = scanners.scan_lines([line], [])
        not_is = [h for h in toxic_hits if h[1] == "not-is-comparison"]
        severities = sorted(h[5] for h in not_is)
        self.assertEqual(severities, ["advisory", "blocking"], toxic_hits)

    def test_same_line_multiple_blocking_and_meta_hits(self):
        line = "事实证明他错了。事实证明她也错了。"
        hits = scanners.scan_blocking_patterns([line])
        self.assertEqual(len(hits), 2, hits)

    def test_same_line_multiple_trailer_hits(self):
        text = "没人知道明天会怎样，也没人知道真相是什么。一切才刚刚开始。"
        hits = scanners.scan_trailer(text)
        self.assertGreaterEqual(len(hits), 3, hits)


if __name__ == "__main__":
    unittest.main()
