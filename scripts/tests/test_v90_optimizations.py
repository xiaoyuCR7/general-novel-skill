#!/usr/bin/env python3
"""v9.0.0 regression & feature tests for benchmark-driven optimizations."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import anti_resolution_guard as arg_mod
import check_text
import slice_genre_pack as sgp


class TestSpanWhitelist(unittest.TestCase):
    def test_same_line_compound_does_not_hide_real_banned_word(self):
        # 复合白名单“一丝不苟”与真实禁用词“一丝”同行时，后者必须仍被检出
        line = "他做事一向一丝不苟，但眼底闪过一丝冷意。"
        self.assertFalse(check_text.is_whitelisted("一丝", line, set()))
        spans = check_text.find_non_whitelisted_spans("一丝", line, set())
        self.assertEqual(len(spans), 1)
        self.assertEqual(line[spans[0][0]:spans[0][1]], "一丝")

        banned, _ = check_text.scan_lines([line], {"一丝"}, whitelist=set())
        self.assertEqual(len(banned), 1)
        self.assertEqual(banned[0][1], "一丝")
        self.assertEqual(banned[0][3], "blocking")

    def test_fully_covered_by_whitelist_is_exempt(self):
        line = "他做事一向一丝不苟，从不敷衍。"
        self.assertTrue(check_text.is_whitelisted("一丝", line, set()))
        self.assertEqual(check_text.find_non_whitelisted_spans("一丝", line, set()), [])
        banned, _ = check_text.scan_lines([line], {"一丝"}, whitelist=set())
        self.assertEqual(banned, [])


class TestVerticalDialogueRelaxation(unittest.TestCase):
    def test_healthy_dialogue_run_24_to_42_chars_not_flagged_by_degradation(self):
        # 3 个长度都在 24–42 字且含对白、差值 ≤5 字的段落应豁免
        text = "\n\n".join([
            "“你刚才说的那笔账，到底是谁经的手？”他抬眼问了一句。",
            "“账本都在库房锁着，你自己去查便是。”周承端着茶杯冷笑。",
            "“若今晚就查呢？你敢把丁字柜钥匙交出来？”沈砚向前一步。",
        ])
        hits = check_text.scan_degradation(text, set(), set())
        self.assertFalse(any(h[0] == "degradation-paragraph" for h in hits), hits)

    def test_pure_narration_uniform_run_still_flagged(self):
        # 纯叙述排比段落无对白，仍应被 degradation-paragraph 捕获
        text = "\n\n".join([
            "他走进廊道查看两侧木柱上的刻痕，灰尘积得很厚。",
            "他转身推开北窗观察院中落叶的动向，风声渐紧了。",
            "他蹲下身子检查青砖缝里的铁屑残留，指尖发凉了。",
        ])
        hits = check_text.scan_degradation(text, set(), set())
        self.assertTrue(any(h[0] == "degradation-paragraph" for h in hits), hits)


class TestAbstractWordScanning(unittest.TestCase):
    def test_narration_flagged_and_dialogue_exempt(self):
        lines = [
            "这一套商业闭环与底层逻辑在宗门里运行得很顺畅。",
            "“咱们得把这套机制和颗粒度对齐。”管事笑着说。",
        ]
        hits = check_text.scan_abstract_words(lines)
        words = [h[1] for h in hits]
        self.assertIn("闭环", words)
        self.assertIn("底层逻辑", words)
        self.assertNotIn("机制", words)
        self.assertNotIn("颗粒度", words)


class TestSliceGenrePack(unittest.TestCase):
    def test_plan_and_write_slice_real_genre_card(self):
        sample = ROOT / "references" / "genres" / "dushi-gaowu.md"
        full = sample.read_text(encoding="utf-8")

        plan_txt = sgp.slice_genre_pack(full, "plan")
        self.assertIn("## 读者契约", plan_txt)
        self.assertIn("## 节奏规范", plan_txt)
        self.assertIn("## 专属禁用词", plan_txt)
        self.assertLess(len(plan_txt), len(full))

        write_txt = sgp.slice_genre_pack(full, "write")
        self.assertIn("## 场景颗粒与正文落点", write_txt)
        self.assertIn("## 专属禁用词", write_txt)
        self.assertNotIn("## 平台适配要点", write_txt)
        self.assertLess(len(write_txt), len(full))

        self.assertEqual(sgp.slice_genre_pack(full, "all"), full)


class TestVolumePacingQuota(unittest.TestCase):
    def test_balanced_volume_passes(self):
        history = ["slow", "medium", "fast", "slow", "medium", "fast", "slow", "medium"]
        passed, violations, summary = arg_mod.check_volume_pacing_quota(history)
        self.assertTrue(passed)
        self.assertEqual(violations, [])
        self.assertEqual(summary["counts"]["fast"], 2)

    def test_consecutive_fast_and_cap_fail(self):
        history = [
            {"chapter": 1, "tier": "fast"},
            {"chapter": 2, "tier": "fast"},
            {"chapter": 3, "tier": "medium"},
            {"chapter": 4, "tier": "fast"},
            {"chapter": 5, "tier": "fast"},
        ]
        passed, violations, _ = arg_mod.check_volume_pacing_quota(
            history, max_fast_per_volume=3, max_consecutive_fast=1, min_slow_ratio=0.15
        )
        self.assertFalse(passed)
        v_types = {v["type"] for v in violations}
        self.assertIn("volume_fast_cap", v_types)
        self.assertIn("consecutive_fast", v_types)
        self.assertIn("low_slow_ratio", v_types)

    def test_cli_pacing_subcommand(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
            json.dump({"tiers": ["slow", "medium", "fast", "slow", "medium"]}, tf)
            path = tf.name
        try:
            import io
            from contextlib import redirect_stdout
            buf = io.StringIO()
            old_argv = sys.argv
            sys.argv = ["anti_resolution_guard.py", "pacing", path, "--json"]
            try:
                with redirect_stdout(buf):
                    rc = arg_mod.main()
            finally:
                sys.argv = old_argv
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["passed"])
        finally:
            Path(path).unlink(missing_ok=True)


class TestCodeRabbitRegressions(unittest.TestCase):
    def test_uncovered_span_count_in_deslop_and_degradation(self):
        # 2 lines each containing both whitelisted 一丝不苟 and standalone 一丝 -> 2 real hits, not 4
        txt = (
            "他办事向来一丝不苟，眼角却闪过一丝冷意。\n"
            "她记录得一丝不苟，嘴角仍带着一丝讽刺。\n"
        )
        detail, _, _ = check_text.deslop_score(txt, {"一丝"}, {"一丝不苟"})
        self.assertEqual(detail["raw"]["banned_count"], 2)
        deg = check_text.scan_degradation(txt, {"一丝"}, {"一丝不苟"})
        self.assertFalse(any(h[0] == "degradation-banned" for h in deg), deg)

    def test_dialogue_run_before_narration_run_still_flags_narration(self):
        text = "\n\n".join([
            "“你刚才说的那笔账，到底是谁经的手？”他抬眼问了一句。",
            "“账本都在库房锁着，你自己去查便是。”周承端着茶杯冷笑。",
            "“若今晚就查呢？你敢把丁字柜钥匙交出来？”沈砚向前一步。",
            "风吹过廊柱，灯笼晃了两下，阴影落在石阶上。",
            "他走进廊道查看两侧木柱上的刻痕，灰尘积得很厚。",
            "他转身推开北窗观察院中落叶的动向，风声渐紧了。",
            "他蹲下身子检查青砖缝里的铁屑残留，指尖发凉了。",
        ])
        hits = check_text.scan_degradation(text, set(), set())
        self.assertTrue(any(h[0] == "degradation-paragraph" for h in hits), hits)

    def test_check_abstract_words_without_gate_report(self):
        import subprocess, tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
            f.write("这一套商业闭环运行得很顺畅。\n")
            tmp = Path(f.name)
        try:
            r = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "check_text.py"),
                 str(tmp), "--check-abstract-words", "--fail-on", "all"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
            )
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn("现代抽象词", r.stdout)
            self.assertIn("闭环", r.stdout)
        finally:
            tmp.unlink(missing_ok=True)

    def test_pacing_rejects_invalid_history_envelope(self):
        import subprocess, tempfile
        for payload in ({"history": ["fast", "fast"]}, {"tiers": "fast"}):
            with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as f:
                json.dump(payload, f, ensure_ascii=False)
                tmp = Path(f.name)
            try:
                r = subprocess.run(
                    [sys.executable, str(ROOT / "scripts" / "anti_resolution_guard.py"),
                     "pacing", str(tmp)],
                    capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
                )
                self.assertEqual(r.returncode, 2, f"{payload}: {r.stdout} {r.stderr}")
            finally:
                tmp.unlink(missing_ok=True)
        for ok_payload in ([], {"tiers": []}):
            with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as f:
                json.dump(ok_payload, f, ensure_ascii=False)
                tmp = Path(f.name)
            try:
                r = subprocess.run(
                    [sys.executable, str(ROOT / "scripts" / "anti_resolution_guard.py"),
                     "pacing", str(tmp)],
                    capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
                )
                self.assertEqual(r.returncode, 0, f"{ok_payload}: {r.stdout} {r.stderr}")
            finally:
                tmp.unlink(missing_ok=True)

    def test_mcp_check_text_args_forward_new_flags(self):
        try:
            mcp_dir = str(ROOT / "mcp_server")
            if mcp_dir not in sys.path:
                sys.path.insert(0, mcp_dir)
            import server as mcp_srv
        except ImportError as exc:
            self.skipTest(f"MCP server 可选依赖未安装：{exc}")
        args = mcp_srv._check_text_args(
            "ch01.md", max_avg_para=42, check_abstract_words=True,
        )
        self.assertIn("--gate-report", args)
        self.assertIn("--max-avg-para", args)
        self.assertIn("42", args)
        self.assertIn("--check-abstract-words", args)


if __name__ == "__main__":
    unittest.main()
