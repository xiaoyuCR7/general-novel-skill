#!/usr/bin/env python3
"""AST regression tests ensuring explicit UTF-8 encoding on text file I/O."""

import ast
import pathlib
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def _iter_python_files():
    for path in sorted(REPO_ROOT.rglob("*.py")):
        if any(part in {".git", "__pycache__", ".pytest_cache"} for part in path.parts):
            continue
        yield path


def _find_missing_encoding_calls(path: pathlib.Path):
    """Return list of (lineno, kind) for text open/read_text/write_text lacking encoding."""
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src, str(path))
    findings = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        kw_names = {k.arg for k in node.keywords if k.arg}
        # Built-in open(...)
        if isinstance(fn, ast.Name) and fn.id == "open":
            mode = None
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                mode = node.args[1].value
            for kw in node.keywords:
                if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                    mode = kw.value.value
            if isinstance(mode, str) and "b" in mode:
                continue
            if "encoding" not in kw_names:
                findings.append((node.lineno, "open"))
        # Path.read_text() / Path.write_text() (skip common.read_text/write_text wrappers)
        elif isinstance(fn, ast.Attribute) and fn.attr in ("read_text", "write_text"):
            if isinstance(fn.value, ast.Name) and fn.value.id == "common":
                continue
            if "encoding" not in kw_names:
                if fn.attr == "read_text" and len(node.args) >= 1:
                    continue
                if fn.attr == "write_text" and len(node.args) >= 2:
                    continue
                findings.append((node.lineno, f".{fn.attr}()"))
    return findings


class TestEncodingHygiene(unittest.TestCase):
    def test_no_missing_utf8_encoding_in_python_files(self):
        violations = []
        for path in _iter_python_files():
            for lineno, kind in _find_missing_encoding_calls(path):
                rel = path.relative_to(REPO_ROOT)
                violations.append(f"{rel}:{lineno} ({kind})")
        self.assertEqual(
            violations,
            [],
            "Text I/O calls missing explicit encoding='utf-8':\n" + "\n".join(violations),
        )

    def test_llm_writer_error_body_uses_utf8_replace_and_logs_read_error(self):
        src = (REPO_ROOT / "scripts" / "llm_writer.py").read_text(encoding="utf-8")
        self.assertIn('decode("utf-8", errors="replace")', src)
        self.assertNotIn("except Exception:\n            pass", src)


if __name__ == "__main__":
    unittest.main()
