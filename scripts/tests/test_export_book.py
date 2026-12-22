#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_export_book.py — export_book.py 单元测试。"""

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

import export_book


class TestExportBook(unittest.TestCase):
    def _make_book(self, tmp: Path, name: str = "测试小说") -> Path:
        book_dir = tmp / name
        (book_dir / "正文").mkdir(parents=True, exist_ok=True)
        return book_dir

    def test_natural_sorting_flat_chapters(self):
        with tempfile.TemporaryDirectory() as td:
            book = self._make_book(Path(td))
            body = book / "正文"
            (body / "第10章_终局.md").write_text("# 第10章 终局\n\n第十章内容。", encoding="utf-8")
            (body / "第2章_转折.md").write_text("# 第2章 转折\n\n第二章内容。", encoding="utf-8")
            (body / "第001章.md").write_text("第1章 开篇\n\n第一章内容。", encoding="utf-8")

            res = export_book.export_book(book, fmt="txt", include_toc=True)
            out_path = Path(res["output"])
            self.assertTrue(out_path.exists())
            text = out_path.read_text(encoding="utf-8")

            idx1 = text.find("第一章内容")
            idx2 = text.find("第二章内容")
            idx10 = text.find("第十章内容")
            self.assertGreater(idx1, 0)
            self.assertLess(idx1, idx2)
            self.assertLess(idx2, idx10)
            self.assertEqual(res["chapters"], 3)

    def test_volume_subdirectories_sorting(self):
        with tempfile.TemporaryDirectory() as td:
            book = self._make_book(Path(td))
            vol1 = book / "正文" / "第1卷_起势"
            vol2 = book / "正文" / "第2卷_破局"
            vol10 = book / "正文" / "第10卷_终章"
            for v in (vol1, vol2, vol10):
                v.mkdir(parents=True)

            (vol10 / "第20章.md").write_text("# 第20章 尾声\n\n卷十内容。", encoding="utf-8")
            (vol2 / "第5章.md").write_text("# 第5章 破局\n\n卷二内容。", encoding="utf-8")
            (vol1 / "第1章.md").write_text("# 第1章 起势\n\n卷一内容。", encoding="utf-8")

            res = export_book.export_book(book, fmt="txt", include_toc=True)
            text = Path(res["output"]).read_text(encoding="utf-8")

            self.assertIn("[第1卷_起势]", text)
            self.assertIn("[第2卷_破局]", text)
            self.assertIn("[第10卷_终章]", text)
            self.assertLess(text.find("卷一内容"), text.find("卷二内容"))
            self.assertLess(text.find("卷二内容"), text.find("卷十内容"))

    def test_chinese_volume_sorting(self):
        with tempfile.TemporaryDirectory() as td:
            book = self._make_book(Path(td))
            for vol_name, ch_name in (("第十卷", "第10章.md"), ("第二卷", "第2章.md"), ("第一卷", "第1章.md")):
                d = book / "正文" / vol_name
                d.mkdir(parents=True)
                (d / ch_name).write_text(f"# {vol_name}\n\n{vol_name}正文。", encoding="utf-8")

            chapters = export_book.collect_chapters(book)
            self.assertEqual([c["volume"] for c in chapters], ["第一卷", "第二卷", "第十卷"])

    def test_chapters_filter(self):
        with tempfile.TemporaryDirectory() as td:
            book = self._make_book(Path(td))
            body = book / "正文"
            for i in range(1, 7):
                (body / f"第{i:03d}章.md").write_text(f"第{i}章 标题{i}\n\n正文{i}。", encoding="utf-8")

            res = export_book.export_book(book, fmt="txt", chapters_spec="1,3-5")
            text = Path(res["output"]).read_text(encoding="utf-8")
            self.assertEqual(res["chapters"], 4)
            for i in (1, 3, 4, 5):
                self.assertIn(f"正文{i}。", text)
            for i in (2, 6):
                self.assertNotIn(f"正文{i}。", text)

    def test_txt_strips_markdown_and_author_note(self):
        with tempfile.TemporaryDirectory() as td:
            book = self._make_book(Path(td))
            sample = (
                "# 第1章 雨夜\n\n"
                "他看着**红色**的倒计时，*心跳*加快，打开了[链接](https://example.com)。\n\n\n\n"
                "---\n\n"
                "这里是正文第二段，包含`行内代码`。\n\n"
                "> 一句引文。\n\n"
                "---\n"
                "作者有话说：求收藏求追读！\n"
            )
            (book / "正文" / "第001章.md").write_text(sample, encoding="utf-8")

            res = export_book.export_book(book, fmt="txt", include_toc=False)
            text = Path(res["output"]).read_text(encoding="utf-8")

            self.assertTrue(text.startswith("第1章 雨夜\n\n"))
            self.assertNotIn("# 第1章", text)
            self.assertNotIn("**红色**", text)
            self.assertIn("他看着红色的倒计时，心跳加快，打开了链接。", text)
            self.assertIn("包含行内代码。", text)
            self.assertIn("一句引文。", text)
            self.assertNotIn("> ", text)
            self.assertNotIn("---", text)
            self.assertNotIn("作者有话说", text)
            self.assertNotIn("\n\n\n", text)

    def test_md_output_and_toc_word_count(self):
        with tempfile.TemporaryDirectory() as td:
            book = self._make_book(Path(td), name="演示书名")
            (book / "正文" / "第001章.md").write_text(
                "第1章 初遇\n\n你好世界。\n\n第二段。", encoding="utf-8"
            )
            (book / "正文" / "第002章.md").write_text(
                "# 第2章 重逢\n\n再见朋友。", encoding="utf-8"
            )

            res = export_book.export_book(book, fmt="md", include_toc=True)
            text = Path(res["output"]).read_text(encoding="utf-8")

            self.assertTrue(text.startswith("# 演示书名\n"))
            self.assertIn("## 目录", text)
            self.assertIn(f"- 总字数：{res['total_words']} 字", text)
            self.assertIn("## 第1章 初遇", text)
            self.assertIn("## 第2章 重逢", text)
            self.assertEqual(res["chapters"], 2)
            # "你好世界。第二段。" (9) + "再见朋友。" (5) = 14
            self.assertEqual(res["total_words"], 14)

    def test_crlf_line_endings(self):
        with tempfile.TemporaryDirectory() as td:
            book = self._make_book(Path(td))
            (book / "正文" / "第001章.md").write_text("第1章 测试\n\n第一段。\n\n第二段。", encoding="utf-8")

            out_lf = Path(td) / "out_lf.txt"
            out_crlf = Path(td) / "out_crlf.txt"

            export_book.export_book(book, fmt="txt", output_path=out_lf, crlf=False)
            export_book.export_book(book, fmt="txt", output_path=out_crlf, crlf=True)

            self.assertNotIn(b"\r\n", out_lf.read_bytes())
            self.assertIn(b"\r\n", out_crlf.read_bytes())
            self.assertNotIn(b"\n", out_crlf.read_bytes().replace(b"\r\n", b""))

    def test_error_cases(self):
        with tempfile.TemporaryDirectory() as td:
            missing_book = Path(td) / "nonexistent"
            rc = export_book.main(["--book", str(missing_book)])
            self.assertNotEqual(rc, 0)

            no_body_book = Path(td) / "no_body"
            no_body_book.mkdir()
            rc = export_book.main(["--book", str(no_body_book)])
            self.assertNotEqual(rc, 0)

            empty_book = self._make_book(Path(td), name="empty_book")
            rc = export_book.main(["--book", str(empty_book)])
            self.assertNotEqual(rc, 0)

            valid_book = self._make_book(Path(td), name="valid_book")
            (valid_book / "正文" / "第001章.md").write_text("第1章 标题\n\n内容。", encoding="utf-8")

            for bad_spec in ("abc", "5-2", "1-", "-3", "0", "1,,3", ""):
                rc = export_book.main(["--book", str(valid_book), "--chapters", bad_spec])
                self.assertNotEqual(rc, 0, f"Expected failure for --chapters {bad_spec!r}")

            rc = export_book.main(["--book", str(valid_book), "--chapters", "99"])
            self.assertNotEqual(rc, 0)

    def test_novel_cli_export_forwarding(self):
        with tempfile.TemporaryDirectory() as td:
            book = self._make_book(Path(td), name="cli_book")
            (book / "正文" / "第001章.md").write_text("第1章 标题\n\n内容。", encoding="utf-8")
            out_file = Path(td) / "cli_out.txt"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "novel-cli.py"),
                    "export",
                    "--book",
                    str(book),
                    "--format",
                    "txt",
                    "--toc",
                    "--output",
                    str(out_file),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(out_file.exists())
            self.assertIn("第1章 标题", out_file.read_text(encoding="utf-8"))


    def test_export_docx_structure_and_content(self):
        import xml.etree.ElementTree as ET
        import zipfile

        with tempfile.TemporaryDirectory() as td:
            book = self._make_book(Path(td), name="docx_book")
            (book / "正文" / "第一卷").mkdir(parents=True, exist_ok=True)
            (book / "正文" / "第一卷" / "第001章.md").write_text(
                "# 第1章 开端\n\n第一段 <测试> & 内容。\n\n第二段。", encoding="utf-8"
            )
            out = Path(td) / "out.docx"
            res = export_book.export_book(book, fmt="docx", output_path=out, include_toc=True)
            self.assertEqual(res["format"], "docx")
            self.assertEqual(res["chapters"], 1)
            self.assertTrue(out.exists())
            with zipfile.ZipFile(out, "r") as zf:
                names = set(zf.namelist())
                for req in ("[Content_Types].xml", "_rels/.rels", "word/document.xml", "word/styles.xml"):
                    self.assertIn(req, names)
                    ET.fromstring(zf.read(req))
                doc_xml = zf.read("word/document.xml").decode("utf-8")
                self.assertIn("docx_book", doc_xml)
                self.assertIn("第一卷", doc_xml)
                self.assertIn("第1章 开端", doc_xml)
                self.assertIn("第一段 &lt;测试&gt; &amp; 内容。", doc_xml)

    def test_export_epub_structure_and_content(self):
        import xml.etree.ElementTree as ET
        import zipfile

        with tempfile.TemporaryDirectory() as td:
            book = self._make_book(Path(td), name="epub_book")
            (book / "正文" / "第001章.md").write_text(
                "# 第1章 雾起\n\n夜色很沉。\n\n灯亮了。", encoding="utf-8"
            )
            out = Path(td) / "out.epub"
            res = export_book.export_book(book, fmt="epub", output_path=out, include_toc=True)
            self.assertEqual(res["format"], "epub")
            self.assertEqual(res["chapters"], 1)
            self.assertTrue(out.exists())
            with zipfile.ZipFile(out, "r") as zf:
                infos = zf.infolist()
                self.assertEqual(infos[0].filename, "mimetype")
                self.assertEqual(infos[0].compress_type, zipfile.ZIP_STORED)
                self.assertEqual(zf.read("mimetype"), b"application/epub+zip")
                names = set(zf.namelist())
                for req in ("META-INF/container.xml", "OEBPS/content.opf", "OEBPS/nav.xhtml", "OEBPS/chap_001.xhtml"):
                    self.assertIn(req, names)
                    ET.fromstring(zf.read(req))
                chap_xml = zf.read("OEBPS/chap_001.xhtml").decode("utf-8")
                self.assertIn("第1章 雾起", chap_xml)
                self.assertIn("夜色很沉。", chap_xml)

    def test_novel_cli_export_docx_and_epub(self):
        with tempfile.TemporaryDirectory() as td:
            book = self._make_book(Path(td), name="cli_rich")
            (book / "正文" / "第001章.md").write_text("第1章 标题\n\n正文。", encoding="utf-8")
            for fmt in ("docx", "epub"):
                out_file = Path(td) / f"cli_out.{fmt}"
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(REPO_ROOT / "novel-cli.py"),
                        "export",
                        "--book",
                        str(book),
                        "--format",
                        fmt,
                        "--toc",
                        "--output",
                        str(out_file),
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertTrue(out_file.exists())

if __name__ == "__main__":
    unittest.main()
