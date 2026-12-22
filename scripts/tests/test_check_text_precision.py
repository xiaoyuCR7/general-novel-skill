#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for no-only precision, gate_repair hints, and straight-quote detection."""

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import gate_repair
from text_checks import scanners


class TestCheckTextPrecisionAndPunct(unittest.TestCase):
    def _no_only_severities(self, line):
        _, toxic = scanners.scan_lines([line], [])
        return [h[5] for h in toxic if h[1] == "no-only"]

    def test_fp2_literal_ledger_contrast_is_advisory(self):
        self.assertEqual(
            self._no_only_severities("账本上没有批注，只有一行红字。"),
            ["advisory"],
        )

    def test_fp4_sensory_contrast_is_advisory(self):
        self.assertEqual(
            self._no_only_severities("空气里没有风，只有消毒水和铁锈味。"),
            ["advisory"],
        )

    def test_abstract_emotional_no_only_stays_blocking(self):
        for line in (
            "没有退路，只有前进。",
            "他脸上没有怨恨，只有平静。",
            "屋里没有恐惧，只有绝望。",
        ):
            with self.subTest(line=line):
                self.assertEqual(self._no_only_severities(line), ["blocking"])

    def test_fn3_english_straight_quote_detected(self):
        hits = scanners.scan_structure('他冷笑一声，"你以为这样就能赢吗"')
        sq = [h for h in hits if h[0] == "en-straight-quote"]
        self.assertEqual(len(sq), 1, hits)
        self.assertIn("你以为这样就能赢吗", sq[0][2])

    def test_clean_chinese_quotes_not_flagged_as_straight_quote(self):
        hits = scanners.scan_structure("他冷笑一声，“你以为这样就能赢吗？”")
        self.assertFalse(any(h[0] == "en-straight-quote" for h in hits))

    def test_gate_repair_no_only_hints_are_situational(self):
        hints = gate_repair.GATE_B_REWRITE["no-only"]
        joined = "\n".join(hints)
        self.assertIn("动作切面", joined)
        self.assertIn("感官切片", joined)
        self.assertIn("留白处理", joined)


if __name__ == "__main__":
    unittest.main()
