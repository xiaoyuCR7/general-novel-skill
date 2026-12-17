#!/usr/bin/env python3
"""slice_genre_pack.py — 按创作阶段切片读取题材卡（plan / write / all）。

用法:
  python scripts/slice_genre_pack.py references/genres/dushi-gaowu.md --stage plan
  python scripts/slice_genre_pack.py references/genres/dushi-gaowu.md --stage write
  python scripts/slice_genre_pack.py references/genres/wuxia.md --stage all

说明:
  - plan 阶段保留定位、爽点、冲突、节奏、成长体系、平台适配与开篇要点。
  - write 阶段保留场景颗粒、对话声线、常见雷区、专属禁用词与正文层规范。
  - 若文件缺少标准 `## ` 二级标题或切片为空，自动回退返回全文。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PLAN_SECTIONS = (
    "读者契约",
    "爽点类型",
    "冲突发动机",
    "节奏规范",
    "成长体系",
    "平台适配要点",
    "开篇要点",
    "专属禁用词",
)

WRITE_SECTIONS = (
    "场景颗粒与正文落点",
    "对话与声线",
    "常见雷区与禁止漂移",
    "专属禁用词",
    "正文层规范",
)

_HEADING_RE = re.compile(r"^##\s+(.+?)\s*$")


def _matches_stage(heading: str, targets: tuple[str, ...]) -> bool:
    clean = heading.strip()
    return any(clean == t or clean.startswith(t) for t in targets)


def slice_genre_pack(text: str, stage: str = "all") -> str:
    """按阶段裁剪题材卡 Markdown 文本。

    Args:
        text: 题材卡完整 Markdown 文本。
        stage: "plan" | "write" | "all"。

    Returns:
        裁剪后的 Markdown 文本；未知标题结构或无匹配节时返回原文。
    """
    if stage == "all":
        return text
    if stage not in ("plan", "write"):
        raise ValueError(f"Unsupported stage: {stage!r} (expected plan, write, or all)")

    targets = PLAN_SECTIONS if stage == "plan" else WRITE_SECTIONS
    lines = text.splitlines(keepends=True)

    preamble: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    current_heading: str | None = None
    current_buf: list[str] = []

    for line in lines:
        m = _HEADING_RE.match(line.rstrip("\r\n"))
        if m:
            if current_heading is None:
                preamble = current_buf
            else:
                sections.append((current_heading, current_buf))
            current_heading = m.group(1)
            current_buf = [line]
        else:
            current_buf.append(line)

    if current_heading is None:
        return text
    sections.append((current_heading, current_buf))

    kept: list[str] = []
    for heading, buf in sections:
        if _matches_stage(heading, targets):
            kept.extend(buf)

    if not kept:
        return text
    return "".join(preamble) + "".join(kept)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass

    ap = argparse.ArgumentParser(description="按阶段（plan/write/all）切片读取题材卡")
    ap.add_argument("genre_file", help="题材卡 Markdown 文件路径")
    ap.add_argument(
        "--stage",
        choices=["plan", "write", "all"],
        default="all",
        help="切片阶段：plan（规划/排纲）、write（起草正文）、all（全文）",
    )
    args = ap.parse_args(argv)

    path = Path(args.genre_file)
    if not path.is_file():
        print(f"错误：题材卡不存在 {path}", file=sys.stderr)
        return 2

    text = path.read_text(encoding="utf-8-sig")
    sys.stdout.write(slice_genre_pack(text, stage=args.stage))
    return 0


if __name__ == "__main__":
    sys.exit(main())
