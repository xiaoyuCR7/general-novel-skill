# -*- coding: utf-8 -*-
"""stage.py — 全书章节数估算、动态写作阶段判定与里程碑提取。"""

import json
import re
from pathlib import Path
from typing import Dict, Optional

from .constants import (
    BUDGET_RATIOS,
    CONTEXT_STAGES,
    _FALLBACK_CONTEXT_STAGES,
)
from .io_verify import read_file_safe

# =========================================================
# 动态阶段判定（v1.1 新增）
# =========================================================

def _estimate_total_chapters(book_dir: Path, reader=None) -> Optional[int]:
    """估算全书计划章数。

    优先从 大纲/总纲.md 中提取「第X卷」的总章数线索，
    其次统计 大纲/ 目录下章纲文件数量作为估算值。

    Returns:
        估算的总章数，无法推算时返回 None。
    """
    outline_dir = book_dir / "大纲"

    # 方法1：读总纲，查找「第X卷」以及卷内章数信息
    master_outline = outline_dir / "总纲.md"
    if master_outline.exists():
        content = (reader or read_file_safe)(master_outline)
        # 查找"全书X章"、"共X章"、"总计X章"等表述
        total_match = re.search(r"(?:全书|共|总计|计划).*?(\d+)\s*章", content)
        if total_match:
            try:
                return int(total_match.group(1))
            except ValueError:
                pass

        # 常见总纲直接写“第1-50章”或“第951—1000章”，不一定带卷标题。
        ranges = re.findall(r"第\s*(\d+)\s*[-—~～至到]\s*(\d+)\s*章", content)
        if ranges:
            return max(max(int(start), int(end)) for start, end in ranges)

        # 查找「第X卷」中的章节分配信息，如"第X卷：第n-m章"
        volume_chapters = re.findall(r"第[一二三四五六七八九十百\d]+卷.*?第(\d+).*?第(\d+)\s*章", content)
        if volume_chapters:
            max_ch = 0
            for start, end in volume_chapters:
                try:
                    max_ch = max(max_ch, int(start), int(end))
                except ValueError:
                    continue
            if max_ch > 0:
                return max_ch

        # 统计卷数，按每卷平均章数估算
        volumes = re.findall(r"第[一二三四五六七八九十百\d]+卷", content)
        if len(volumes) > 0:
            # 看总纲中是否提到每卷章数
            chapters_per_volume = re.findall(r"(?:每卷|卷均).*?(\d+)\s*章", content)
            if chapters_per_volume:
                try:
                    return len(volumes) * int(chapters_per_volume[0])
                except ValueError:
                    pass
            # 默认每卷20章估算
            return len(volumes) * 20

    # 方法2：统计大纲目录下章纲文件数量
    if outline_dir.exists():
        chapter_files = list(outline_dir.glob("章纲_*.md"))
        if chapter_files:
            return len(chapter_files)

    return None


def determine_stage(book_dir: Path, target_chapter: int, reader=None) -> str:
    """根据目标章节与全书进度判定当前阶段。

    Args:
        book_dir: 书籍工程目录。
        target_chapter: 目标章节号。

    Returns:
        阶段名：opening / development / deepwater / finale。
        无法推算总章数时默认返回 "development"。
    """
    total = _estimate_total_chapters(book_dir, reader=reader)
    if total is None or total <= 0:
        return "development"

    ratio = target_chapter / total
    stages = CONTEXT_STAGES or _FALLBACK_CONTEXT_STAGES

    for stage_name, stage_config in stages.items():
        low, high = stage_config["range"]
        if low <= ratio < high:
            return stage_name

    # ratio == 1.0 或溢出时归入 finale
    if ratio >= 0.75:
        return "finale"
    return "development"


# =========================================================
# 动态预算比例（v1.1 新增）
# =========================================================

def get_dynamic_budget_ratios(stage: str) -> Dict[str, float]:
    """根据阶段获取动态预算比例。

    Args:
        stage: 阶段名（opening/development/deepwater/finale）。

    Returns:
        组件名到比例的字典。如果阶段无效，返回静态默认值 BUDGET_RATIOS。
    """
    stages = CONTEXT_STAGES or _FALLBACK_CONTEXT_STAGES
    if stage in stages and "ratios" in stages[stage]:
        return dict(stages[stage]["ratios"])
    return dict(BUDGET_RATIOS)


# =========================================================
# 里程碑提取（v1.1 新增：finale 阶段终局储备）
# =========================================================

def extract_milestone_content(book_dir: Path, reader=None) -> str:
    """从总纲中提取与终局相关的段落。

    搜索包含「终局」「结局」「最终」「大结局」关键词的段落。

    Returns:
        匹配的段落文本，无匹配时返回空字符串。
    """
    master_outline = book_dir / "大纲" / "总纲.md"
    if not master_outline.exists():
        return ""

    content = (reader or read_file_safe)(master_outline)
    if not content:
        return ""

    milestone_keywords = ["终局", "结局", "最终", "大结局"]
    matched_paragraphs = []

    # 按空行分段
    paragraphs = re.split(r"\n\s*\n", content)
    for para in paragraphs:
        for keyword in milestone_keywords:
            if keyword in para:
                matched_paragraphs.append(para.strip())
                break

    return "\n\n".join(matched_paragraphs)
