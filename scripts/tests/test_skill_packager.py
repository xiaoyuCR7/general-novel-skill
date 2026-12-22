#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_skill_packager.py — skill_packager.py 回归测试。"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent
REPO_ROOT = SCRIPTS_DIR.parent

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import skill_packager


class TestSkillPackager(unittest.TestCase):
    def test_quality_checker_bundles_text_checks_and_runs_help(self):
        """打包 quality_checker 时应包含 scripts/text_checks/ 且 check_text.py --help 可直接运行。"""
        with tempfile.TemporaryDirectory() as td:
            pkg_dir = skill_packager.package_micro_skill(
                "quality_checker", Path(td), REPO_ROOT
            )
            pkg_text_checks = pkg_dir / "scripts" / "text_checks"
            self.assertTrue(pkg_text_checks.is_dir())
            self.assertTrue((pkg_text_checks / "__init__.py").is_file())

            src_modules = {
                p.name for p in (SCRIPTS_DIR / "text_checks").glob("*.py")
            }
            dst_modules = {p.name for p in pkg_text_checks.glob("*.py")}
            self.assertEqual(src_modules, dst_modules)
            self.assertFalse((pkg_text_checks / "__pycache__").exists())

            entry = pkg_dir / "scripts" / "check_text.py"
            proc = subprocess.run(
                [sys.executable, str(entry), "--help"],
                cwd=str(pkg_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
            )
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"check_text.py --help failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            self.assertNotIn("ModuleNotFoundError", proc.stderr)


    def test_context_manager_bundles_context_pkg_and_runs_help(self):
        """打包 context_manager 时应包含 scripts/context_pkg/ 且 context_manager.py --help 可直接运行。"""
        with tempfile.TemporaryDirectory() as td:
            pkg_dir = skill_packager.package_micro_skill(
                "context_manager", Path(td), REPO_ROOT
            )
            pkg_context = pkg_dir / "scripts" / "context_pkg"
            self.assertTrue(pkg_context.is_dir())
            self.assertTrue((pkg_context / "__init__.py").is_file())

            src_modules = {
                p.name for p in (SCRIPTS_DIR / "context_pkg").glob("*.py")
            }
            dst_modules = {p.name for p in pkg_context.glob("*.py")}
            self.assertEqual(src_modules, dst_modules)
            self.assertFalse((pkg_context / "__pycache__").exists())

            entry = pkg_dir / "scripts" / "context_manager.py"
            proc = subprocess.run(
                [sys.executable, str(entry), "--help"],
                cwd=str(pkg_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
            )
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"context_manager.py --help failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            self.assertNotIn("ModuleNotFoundError", proc.stderr)


    def test_rhythm_engine_bundles_beat_sheet_pkg_and_runs_help(self):
        """打包 rhythm_engine 时应包含 scripts/beat_sheet_pkg/ 且 beat_sheet_generator.py --help 可直接运行。"""
        with tempfile.TemporaryDirectory() as td:
            pkg_dir = skill_packager.package_micro_skill(
                "rhythm_engine", Path(td), REPO_ROOT
            )
            pkg_beat_sheet = pkg_dir / "scripts" / "beat_sheet_pkg"
            self.assertTrue(pkg_beat_sheet.is_dir())
            self.assertTrue((pkg_beat_sheet / "__init__.py").is_file())

            src_modules = {
                p.name for p in (SCRIPTS_DIR / "beat_sheet_pkg").glob("*.py")
            }
            dst_modules = {p.name for p in pkg_beat_sheet.glob("*.py")}
            self.assertEqual(src_modules, dst_modules)
            self.assertFalse((pkg_beat_sheet / "__pycache__").exists())

            entry = pkg_dir / "scripts" / "beat_sheet_generator.py"
            proc = subprocess.run(
                [sys.executable, str(entry), "--help"],
                cwd=str(pkg_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
            )
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"beat_sheet_generator.py --help failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            self.assertNotIn("ModuleNotFoundError", proc.stderr)



    def test_generated_plugins_exclude_tests_and_pycache(self):
        """打包生成的平台插件不得包含 scripts/tests/、__pycache__/、*.pyc 或 .pytest_cache/。"""
        for platform in ("claude_skill", "cursor_skill", "trae_skill"):
            with self.subTest(platform=platform), tempfile.TemporaryDirectory() as td:
                plugin_dir = skill_packager.generate_plugin(
                    platform, Path(td), REPO_ROOT
                )
                bad = []
                for p in plugin_dir.rglob("*"):
                    if any(part in {"__pycache__", ".pytest_cache"} for part in p.parts):
                        bad.append(str(p.relative_to(plugin_dir)))
                    elif p.suffix in {".pyc", ".pyo"}:
                        bad.append(str(p.relative_to(plugin_dir)))
                    elif "scripts" in p.parts and "tests" in p.parts:
                        bad.append(str(p.relative_to(plugin_dir)))
                self.assertEqual(
                    bad,
                    [],
                    f"Plugin {platform} leaked test/cache files: {bad[:10]}",
                )

    def test_claude_skill_includes_plugin_manifest(self):
        """Claude Skill 打包产物必须包含有效的 .claude-plugin/plugin.json。"""
        import json

        with tempfile.TemporaryDirectory() as td:
            plugin_dir = skill_packager.generate_plugin("claude_skill", Path(td), REPO_ROOT)
            manifest_path = plugin_dir / ".claude-plugin" / "plugin.json"
            self.assertTrue(manifest_path.exists(), f"Missing {manifest_path}")
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(data.get("name"), "general-novel-skill")
            self.assertEqual((data.get("author") or {}).get("name"), "Evan A. Xiong")

if __name__ == "__main__":
    unittest.main()
