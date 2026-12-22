#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""export_book.py — 零依赖导出书籍正文为 TXT、Markdown、DOCX 或 EPUB（纯标准库）。

用法:
    python scripts/export_book.py --book "demo/看见倒计时的骑手"
    python scripts/export_book.py --book "demo/看见倒计时的骑手" --format txt --toc
    python scripts/export_book.py --book "demo/看见倒计时的骑手" --format md --toc --chapters 1-3
    python scripts/export_book.py --book "demo/看见倒计时的骑手" --format txt --crlf --output out.txt
"""

import argparse
import re
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from xml.sax.saxutils import escape as xml_escape
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

# 兼容独立脚本运行与包内导入
_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from common import count_chars, parse_chapter_number, reconfigure_utf8_stdio

_NATURAL_CHUNK_RE = re.compile(r"(\d+)")
_HR_RE = re.compile(r"^\s*(?:---+|\*\*\*+|___+)\s*$")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_AUTHOR_NOTE_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:\*\*|【|\[)?\s*"
    r"(?:作者有话说|作者的话|作话|作者注|创作备注|章节备注|PS[:：]?)"
    r"(?:\*\*|】|\])?\s*[:：]?\s*",
    re.IGNORECASE,
)
_BOLD_ASTERISK_RE = re.compile(r"\*\*(.+?)\*\*")
_BOLD_UNDERSCORE_RE = re.compile(r"__(.+?)__")
_ITALIC_ASTERISK_RE = re.compile(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)")
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_BLOCKQUOTE_RE = re.compile(r"^\s*>\s?")
_MULTI_BLANK_RE = re.compile(r"\n{3,}")
_CN_VOLUME_RE = re.compile(r"第([一二三四五六七八九十百零〇两]+)[卷部册]")

_CN_DIGIT = {
    "零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
}


def _cn_to_int(text: str) -> Optional[int]:
    """将常见中文数字（一~九百九十九）转为整数。"""
    if not text:
        return None
    total = 0
    num = 0
    for ch in text:
        if ch in _CN_DIGIT:
            num = _CN_DIGIT[ch]
        elif ch == "十":
            total += (num if num != 0 else 1) * 10
            num = 0
        elif ch == "百":
            total += (num if num != 0 else 1) * 100
            num = 0
        else:
            return None
    return total + num


def _natural_key(text: str) -> Tuple:
    """自然排序键：数字段按整数比较，避免第10章排在第2章前。"""
    parts = _NATURAL_CHUNK_RE.split(text)
    key = []
    for part in parts:
        if part.isdigit():
            key.append((0, int(part), ""))
        else:
            key.append((1, 0, part.lower()))
    return tuple(key)


def _volume_sort_key(volume_name: str) -> Tuple:
    """卷目录排序键：优先识别阿拉伯数字或中文卷号。"""
    if not volume_name:
        return (0, 0, ())
    m_num = re.search(r"第\s*(\d+)\s*[卷部册]", volume_name)
    if m_num:
        return (1, int(m_num.group(1)), _natural_key(volume_name))
    m_cn = _CN_VOLUME_RE.search(volume_name)
    if m_cn:
        cn_val = _cn_to_int(m_cn.group(1))
        if cn_val is not None:
            return (1, cn_val, _natural_key(volume_name))
    return (2, 0, _natural_key(volume_name))


def parse_chapters_spec(spec: str) -> Set[int]:
    """解析章节筛选范围，如 '1-10'、'3'、'1,3-5'。

    格式非法时抛出 ValueError。
    """
    if not spec or not spec.strip():
        raise ValueError("章节范围不能为空，示例：--chapters 1-10 或 1,3-5")

    result: Set[int] = set()
    for raw_part in spec.split(","):
        part = raw_part.strip()
        if not part:
            raise ValueError(f"无效的章节范围片段: '{spec}'")
        if "-" in part:
            pieces = part.split("-")
            if len(pieces) != 2 or not pieces[0].strip().isdigit() or not pieces[1].strip().isdigit():
                raise ValueError(f"无效的章节区间: '{part}'（应为如 1-10 的正整数区间）")
            start = int(pieces[0].strip())
            end = int(pieces[1].strip())
            if start <= 0 or end <= 0:
                raise ValueError(f"章节号必须为正整数: '{part}'")
            if start > end:
                raise ValueError(f"章节区间起始不能大于结束: '{part}'")
            result.update(range(start, end + 1))
        else:
            if not part.isdigit():
                raise ValueError(f"无效的章节号: '{part}'（应为正整数）")
            num = int(part)
            if num <= 0:
                raise ValueError(f"章节号必须为正整数: '{part}'")
            result.add(num)
    return result


def collect_chapters(book_dir: Path) -> List[Dict]:
    """收集并自然排序 <book>/正文/ 下的所有章节 Markdown 文件（含可选卷子目录）。"""
    if not book_dir.exists() or not book_dir.is_dir():
        raise FileNotFoundError(f"书籍目录不存在: {book_dir}")

    body_dir = book_dir / "正文"
    if not body_dir.exists() or not body_dir.is_dir():
        raise FileNotFoundError(f"未找到正文目录: {body_dir}")

    items: List[Dict] = []
    for path in body_dir.rglob("*.md"):
        if not path.is_file():
            continue
        rel = path.relative_to(body_dir)
        # 跳过隐藏文件或隐藏目录
        if any(part.startswith(".") for part in rel.parts):
            continue
        volume = "/".join(rel.parts[:-1]) if len(rel.parts) > 1 else ""
        ch_num = parse_chapter_number(path.stem)
        items.append({
            "path": path,
            "volume": volume,
            "chapter_num": ch_num,
            "sort_key": (
                _volume_sort_key(volume),
                0 if ch_num is not None else 1,
                ch_num if ch_num is not None else 0,
                _natural_key(path.name),
            ),
        })

    if not items:
        raise ValueError(f"正文目录为空，未找到章节 Markdown 文件: {body_dir}")

    items.sort(key=lambda x: x["sort_key"])
    return items


def _strip_trailing_author_note(lines: List[str]) -> List[str]:
    """移除章节末尾由分隔线或明确标记引导的作者有话说/备注。"""
    # 从末尾反向查找最后的水平分隔线
    last_hr = None
    for idx in range(len(lines) - 1, -1, -1):
        if _HR_RE.match(lines[idx]):
            last_hr = idx
            break

    if last_hr is not None:
        after_lines = [ln for ln in lines[last_hr + 1 :] if ln.strip()]
        if after_lines and _AUTHOR_NOTE_RE.match(after_lines[0]):
            return lines[:last_hr]
        if not after_lines:
            return lines[:last_hr]

    # 没有分隔线时，仅在末尾连续几行存在明确“作者有话说/作话”标题时截断
    for idx in range(max(0, len(lines) - 10), len(lines)):
        if _AUTHOR_NOTE_RE.match(lines[idx]):
            return lines[:idx]

    return lines


def _extract_title_and_body(raw_text: str, fallback_title: str) -> Tuple[str, str]:
    """提取章节标题与正文内容（兼容首行有/无 # 标题）。"""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [ln.rstrip() for ln in text.split("\n")]
    lines = _strip_trailing_author_note(lines)

    # 跳过开头空行
    first_idx = None
    for idx, ln in enumerate(lines):
        if ln.strip():
            first_idx = idx
            break

    if first_idx is None:
        return fallback_title, ""

    first_line = lines[first_idx].strip()
    m_head = _HEADING_RE.match(first_line)
    if m_head:
        title = m_head.group(2).strip()
        body_lines = lines[first_idx + 1 :]
    elif re.match(r"^第\s*\d+\s*章(?:\s|$|[:：])", first_line):
        title = first_line
        body_lines = lines[first_idx + 1 :]
    else:
        title = fallback_title
        body_lines = lines[first_idx:]

    return title, "\n".join(body_lines)


def _strip_inline_markdown(line: str) -> str:
    """移除常见行内 Markdown 标记。"""
    line = _LINK_RE.sub(r"\1", line)
    line = _BOLD_ASTERISK_RE.sub(r"\1", line)
    line = _BOLD_UNDERSCORE_RE.sub(r"\1", line)
    line = _ITALIC_ASTERISK_RE.sub(r"\1", line)
    line = _INLINE_CODE_RE.sub(r"\1", line)
    return line


def clean_chapter_txt(raw_text: str, fallback_title: str) -> Tuple[str, str, int]:
    """将单章 Markdown 清洗为适合粘贴平台后台的纯文本。"""
    title, body = _extract_title_and_body(raw_text, fallback_title)
    title = _strip_inline_markdown(title).strip()

    cleaned_lines: List[str] = []
    for ln in body.split("\n"):
        if _HR_RE.match(ln):
            continue
        m_head = _HEADING_RE.match(ln)
        if m_head:
            ln = m_head.group(2).strip()
        else:
            ln = _BLOCKQUOTE_RE.sub("", ln)
        ln = _strip_inline_markdown(ln).rstrip()
        cleaned_lines.append(ln)

    body_text = "\n".join(cleaned_lines)
    body_text = _MULTI_BLANK_RE.sub("\n\n", body_text).strip()
    word_count = count_chars(body_text)
    full_text = f"{title}\n\n{body_text}" if body_text else title
    return title, full_text, word_count


def clean_chapter_md(raw_text: str, fallback_title: str) -> Tuple[str, str, int]:
    """保留干净的 Markdown 章节结构并归一化空行。"""
    title, body = _extract_title_and_body(raw_text, fallback_title)
    body_lines = [ln.rstrip() for ln in body.split("\n")]
    body_text = "\n".join(body_lines)
    body_text = _MULTI_BLANK_RE.sub("\n\n", body_text).strip()
    word_count = count_chars(body_text)
    full_text = f"## {title}\n\n{body_text}" if body_text else f"## {title}"
    return title, full_text, word_count


def _format_toc(
    book_title: str,
    entries: List[Dict],
    total_words: int,
    fmt: str,
) -> str:
    """生成目录与总字数头信息。"""
    has_volumes = any(e["volume"] for e in entries)
    lines: List[str] = []

    if fmt == "md":
        lines.append(f"# {book_title}")
        lines.append("")
        lines.append(f"- 章节数：{len(entries)}")
        lines.append(f"- 总字数：{total_words} 字")
        lines.append("")
        lines.append("## 目录")
        lines.append("")
        last_vol = None
        for e in entries:
            if has_volumes and e["volume"] != last_vol:
                last_vol = e["volume"]
                vol_label = last_vol if last_vol else "未分卷"
                lines.append(f"- **{vol_label}**")
            prefix = "  - " if has_volumes else "- "
            lines.append(f"{prefix}{e['title']}（{e['word_count']} 字）")
    else:
        lines.append(f"《{book_title}》")
        lines.append(f"章节数：{len(entries)} | 总字数：{total_words} 字")
        lines.append("")
        lines.append("目录")
        last_vol = None
        for e in entries:
            if has_volumes and e["volume"] != last_vol:
                last_vol = e["volume"]
                vol_label = last_vol if last_vol else "未分卷"
                lines.append(f"[{vol_label}]")
            lines.append(f"- {e['title']}（{e['word_count']} 字）")

    return "\n".join(lines)


def _default_output_path(book_dir: Path, fmt: str, chapters_spec: Optional[str]) -> Path:
    suffix = ""
    if chapters_spec:
        safe_spec = re.sub(r"[^0-9,\-]+", "_", chapters_spec.strip()).strip("_")
        if safe_spec:
            suffix = f"_ch{safe_spec}"
    filename = f"{book_dir.name}{suffix}.{fmt}"
    return book_dir / "导出" / filename


def _docx_paragraph(text: str, style: Optional[str] = None) -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    escaped = xml_escape(text)
    return f'<w:p>{ppr}<w:r><w:t xml:space="preserve">{escaped}</w:t></w:r></w:p>'


def _write_docx(target: Path, book_title: str, entries: List[Dict], total_words: int, include_toc: bool) -> None:
    """使用纯标准库 zipfile + OOXML 生成基础 .docx 文件。"""
    paragraphs: List[str] = []
    if include_toc:
        paragraphs.append(_docx_paragraph(book_title, "Heading1"))
        paragraphs.append(_docx_paragraph(f"章节数：{len(entries)} | 总字数：{total_words} 字"))
        paragraphs.append(_docx_paragraph("目录", "Heading2"))
        last_vol = None
        has_volumes = any(e["volume"] for e in entries)
        for e in entries:
            if has_volumes and e["volume"] != last_vol:
                last_vol = e["volume"]
                paragraphs.append(_docx_paragraph(f"[{last_vol or '未分卷'}]"))
            paragraphs.append(_docx_paragraph(f"{e['title']}（{e['word_count']} 字）"))

    has_volumes = any(e["volume"] for e in entries)
    last_vol = None
    for e in entries:
        if has_volumes and e["volume"] != last_vol:
            last_vol = e["volume"]
            if last_vol:
                paragraphs.append(_docx_paragraph(last_vol, "Heading1"))
        paragraphs.append(_docx_paragraph(e["title"], "Heading2"))
        _, body = _extract_title_and_body(e["content"], e["title"])
        for line in body.splitlines():
            stripped = line.strip()
            if stripped:
                paragraphs.append(_docx_paragraph(stripped))

    body_xml = "".join(paragraphs)
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{body_xml}<w:sectPr/></w:body></w:document>'
    )
    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '</Types>'
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        '</Relationships>'
    )
    doc_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        '</Relationships>'
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
        '<w:name w:val="Normal"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading1">'
        '<w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr>'
        '<w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading2">'
        '<w:name w:val="heading 2"/><w:pPr><w:outlineLvl w:val="1"/></w:pPr>'
        '<w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>'
        '</w:styles>'
    )
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", rels_xml.encode("utf-8"))
        zf.writestr("word/_rels/document.xml.rels", doc_rels_xml.encode("utf-8"))
        zf.writestr("word/styles.xml", styles_xml.encode("utf-8"))
        zf.writestr("word/document.xml", document_xml.encode("utf-8"))


def _write_epub(target: Path, book_title: str, entries: List[Dict], total_words: int, include_toc: bool) -> None:
    """使用纯标准库 zipfile + XHTML/OPF 生成 EPUB 3.0 电子书。"""
    book_id = f"urn:uuid:{uuid.uuid4()}"
    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    esc_title = xml_escape(book_title)

    container_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" '
        'media-type="application/oebps-package+xml"/></rootfiles></container>'
    )
    css = (
        "body{font-family:serif;line-height:1.8;margin:1em;}"
        "h1{font-size:1.5em;margin-top:1.2em;}"
        "h2{font-size:1.25em;margin-top:1em;}"
        "p{text-indent:2em;margin:0.5em 0;}"
    )

    manifest_items = [
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '<item id="css" href="style.css" media-type="text/css"/>',
    ]
    spine_items: List[str] = []
    nav_links: List[str] = []
    chapter_files: List[Tuple[str, str]] = []

    has_volumes = any(e["volume"] for e in entries)
    last_vol = None
    for idx, e in enumerate(entries, start=1):
        fname = f"chap_{idx:03d}.xhtml"
        item_id = f"chap{idx:03d}"
        manifest_items.append(f'<item id="{item_id}" href="{fname}" media-type="application/xhtml+xml"/>')
        spine_items.append(f'<itemref idref="{item_id}"/>')
        esc_ch_title = xml_escape(e["title"])
        label = f"{e['title']}（{e['word_count']} 字）" if include_toc else e["title"]
        nav_links.append(f'<li><a href="{fname}">{xml_escape(label)}</a></li>')

        body_parts: List[str] = []
        if has_volumes and e["volume"] != last_vol:
            last_vol = e["volume"]
            if last_vol:
                body_parts.append(f"<h1>{xml_escape(last_vol)}</h1>")
        body_parts.append(f"<h2>{esc_ch_title}</h2>")
        _, body = _extract_title_and_body(e["content"], e["title"])
        for line in body.splitlines():
            stripped = line.strip()
            if stripped:
                body_parts.append(f"<p>{xml_escape(stripped)}</p>")

        chap_xhtml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<!DOCTYPE html>'
            '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="zh-CN">'
            f'<head><meta charset="utf-8"/><title>{esc_ch_title}</title>'
            '<link rel="stylesheet" type="text/css" href="style.css"/></head>'
            f'<body>{"".join(body_parts)}</body></html>'
        )
        chapter_files.append((f"OEBPS/{fname}", chap_xhtml))

    toc_meta = f"<p>章节数：{len(entries)} | 总字数：{total_words} 字</p>" if include_toc else ""
    nav_xhtml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<!DOCTYPE html>'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="zh-CN">'
        f'<head><meta charset="utf-8"/><title>{esc_title}</title>'
        '<link rel="stylesheet" type="text/css" href="style.css"/></head>'
        f'<body><h1>{esc_title}</h1>{toc_meta}'
        f'<nav epub:type="toc" id="toc"><h2>目录</h2><ol>{"".join(nav_links)}</ol></nav>'
        '</body></html>'
    )
    opf_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:identifier id="bookid">{book_id}</dc:identifier>'
        f'<dc:title>{esc_title}</dc:title>'
        '<dc:language>zh-CN</dc:language>'
        f'<meta property="dcterms:modified">{modified}</meta>'
        '</metadata>'
        f'<manifest>{"".join(manifest_items)}</manifest>'
        f'<spine>{"".join(spine_items)}</spine>'
        '</package>'
    )

    with zipfile.ZipFile(target, "w") as zf:
        # EPUB 规范要求 mimetype 为第一个条目且不压缩
        zf.writestr("mimetype", b"application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("META-INF/container.xml", container_xml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/style.css", css.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/nav.xhtml", nav_xhtml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("OEBPS/content.opf", opf_xml.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
        for path_in_zip, content in chapter_files:
            zf.writestr(path_in_zip, content.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)



def export_book(
    book_dir: Path,
    fmt: str = "txt",
    output_path: Optional[Path] = None,
    chapters_spec: Optional[str] = None,
    include_toc: bool = False,
    crlf: bool = False,
) -> Dict:
    """执行导出并返回结果摘要 dict。"""
    fmt = fmt.lower()
    if fmt not in ("txt", "md", "docx", "epub"):
        raise ValueError(f"不支持的导出格式: {fmt}（仅支持 txt、md、docx 或 epub）")

    chapters = collect_chapters(book_dir)

    if chapters_spec is not None:
        wanted = parse_chapters_spec(chapters_spec)
        chapters = [ch for ch in chapters if ch["chapter_num"] in wanted]
        if not chapters:
            raise ValueError(f"未找到匹配范围 '{chapters_spec}' 的章节")

    cleaner = clean_chapter_md if fmt == "md" else clean_chapter_txt
    entries: List[Dict] = []
    total_words = 0

    for ch in chapters:
        raw_text = ch["path"].read_text(encoding="utf-8-sig")
        title, content, word_count = cleaner(raw_text, ch["path"].stem)
        total_words += word_count
        entries.append({
            "volume": ch["volume"],
            "title": title,
            "content": content,
            "word_count": word_count,
            "chapter_num": ch["chapter_num"],
            "path": str(ch["path"]),
        })

    target = output_path if output_path is not None else _default_output_path(book_dir, fmt, chapters_spec)
    target.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "docx":
        _write_docx(target, book_dir.name, entries, total_words, include_toc)
    elif fmt == "epub":
        _write_epub(target, book_dir.name, entries, total_words, include_toc)
    else:
        parts: List[str] = []
        if include_toc:
            parts.append(_format_toc(book_dir.name, entries, total_words, fmt))

        has_volumes = any(e["volume"] for e in entries)
        last_vol = None
        for e in entries:
            if has_volumes and e["volume"] != last_vol:
                last_vol = e["volume"]
                if last_vol:
                    if fmt == "md":
                        parts.append(f"# {last_vol}")
                    else:
                        parts.append(last_vol)
            parts.append(e["content"])

        separator = "\n\n---\n\n" if fmt == "md" else "\n\n\n"
        output_text = separator.join(parts) + "\n"

        newline = "\r\n" if crlf else "\n"
        with open(target, "w", encoding="utf-8", newline=newline) as f:
            f.write(output_text)

    return {
        "output": str(target),
        "format": fmt,
        "chapters": len(entries),
        "total_words": total_words,
        "toc": include_toc,
        "crlf": crlf,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="导出书籍正文为 TXT、Markdown、DOCX 或 EPUB 文件（零依赖）"
    )
    parser.add_argument("--book", required=True, help="书籍目录路径")
    parser.add_argument(
        "--format",
        choices=("txt", "md", "docx", "epub"),
        default="txt",
        help="导出格式：txt、md、docx 或 epub（默认 txt）",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="输出文件路径（默认：<book>/导出/<书名>.<format>）",
    )
    parser.add_argument(
        "--chapters",
        default=None,
        help="可选章节筛选，例如：1-10、3、1,3-5",
    )
    parser.add_argument(
        "--toc",
        action="store_true",
        help="包含书名、卷/章目录与总字数",
    )
    parser.add_argument(
        "--crlf",
        action="store_true",
        help="使用 CRLF 换行（兼容 Windows 记事本）",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    reconfigure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        result = export_book(
            book_dir=Path(args.book),
            fmt=args.format,
            output_path=Path(args.output) if args.output else None,
            chapters_spec=args.chapters,
            include_toc=args.toc,
            crlf=args.crlf,
        )
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    print(
        f"导出完成：{result['output']} "
        f"（格式：{result['format']}，章节数：{result['chapters']}，"
        f"总字数：{result['total_words']} 字）"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
