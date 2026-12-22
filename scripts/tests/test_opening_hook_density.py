#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for opening-300-char conflict density check in quality_score.py."""

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import quality_score


class TestOpeningHookDensity(unittest.TestCase):
    def test_flat_opening_flags_low_conflict_density(self):
        flat = (
            "清晨阳光穿过窗帘洒在木桌上，屋内非常安静。林默起床后洗漱完毕，慢慢走到厨房倒了一杯温水，"
            "坐在阳台的藤椅上看着远处的公园和缓缓行驶的公交车。邻居家的小猫趴在窗台上打着盹，"
            "微风轻轻吹过树梢，带来一点湿润的草木气味。他打开笔记本整理今天的日程，"
            "计划先去书店看一会儿书，再去菜市场买些青菜和水果准备晚饭。"
        )
        res = quality_score.check_opening_hook_density(flat)
        self.assertTrue(res["low_density"], res)
        self.assertEqual(res["conflict_hits"], 0)
        struct = quality_score.score_structure(flat + "\n\n" + flat + "\n\n" + flat + "\n\n" + flat)
        self.assertTrue(any("前300字" in i for i in struct["issues"]), struct["issues"])

    def test_commercial_hook_opening_passes_density_check(self):
        hook = (
            "门铃响了第三声，门缝里塞进一张沾血的催缴单，红字写着十分钟内不清账就断电锁门。"
            "林默抓起工牌冲出门，却发现楼道灯全灭，电子表盘停在倒计时00:02:14。"
        )
        res = quality_score.check_opening_hook_density(hook)
        self.assertFalse(res["low_density"], res)
        self.assertGreaterEqual(res["conflict_hits"], 3)
        self.assertGreater(res["conflict_density_per_100"], 0.0)


if __name__ == "__main__":
    unittest.main()
