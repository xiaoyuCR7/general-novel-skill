# -*- coding: utf-8 -*-
"""report.py — 上下文包 Markdown 报告与精简版渲染。"""

import os
from typing import Any, Dict

from .constants import (
    BUDGET_RATIOS,
    STAGE_LABELS,
    VERSION,
)
from .io_verify import _is_link_path, count_chars

def _render_brief_context(context: Dict[str, Any]) -> str:
    """Render the actual compact prompt payload; provenance stays in JSON/report."""
    lines = []
    if not context.get("ready", True):
        lines.append("BLOCKED: " + ", ".join(context.get("errors", [])))
    lines.append(f"# 第{context['target_chapter']}章写作上下文")
    for name, component in context.get("components", {}).items():
        lines.append(f"\n[{name}]")
        if name == "character_cards":
            for legacy in component.get("state_only", []):
                lines.append(f"{legacy['name']} 无独立人物卡；仅使用 {legacy['source']}，未载明事实保持未知。")
            for card in component.get("characters", []):
                lines.append(f"{card['name']}：")
                for omitted in card.get("omitted_sections", []):
                    lines.append(f"省略可选段：{omitted['heading']}")
                lines.append(card.get("content", ""))
        else:
            content = component.get("content", "")
            if content:
                lines.append(content)
    return "\n".join(lines)


# =========================================================
# 上下文报告生成
# =========================================================

def generate_context_report(context: Dict[str, Any]) -> str:
    """生成人类可读的上下文报告"""
    lines = []
    lines.append("# 写作上下文包")
    if not context.get("ready", True):
        lines.append("BLOCKED: " + ", ".join(context.get("errors", [])))
        lines.extend("- 缺少：" + path for path in context.get("missing_required", []))
        if _is_link_path(context.get("book_dir")):
            lines.append("- 书籍目录本身是链接或目录联接，脚本不跟随；请改传真实目录："
                         + os.path.realpath(context["book_dir"]))
        lines.append("先补齐必需信息，或提高预算/由作者确认无损摘录；不得直接写章。")
    lines.append(f"\n生成引擎：context_manager.py v{VERSION}")
    lines.append(f"目标章节：第{context['target_chapter']}章")
    # v1.1: 显示当前阶段
    stage = context.get("stage", "")
    if stage:
        stage_label = STAGE_LABELS.get(stage, stage)
        lines.append(f"当前阶段：{stage_label} ({stage})")
    lines.append(f"预算上限：{context['max_chars']} 字符")
    lines.append(f"实际使用：{context['total_chars']} 字符 ({context['budget_used']}%)")
    for kind, selection in context.get("selection_receipt", {}).get("tracking", {}).items():
        lines.append("- {} 选取：{}，保留 {} 字符，省略明确归档 {} 字符。".format(
            kind, selection["mode"], selection["selected_chars"], selection["omitted_chars"]))
        if selection.get("manual_review_required"):
            lines.append("  存在旧格式或未知分区，未按章龄删除；" + selection["next_action"])
    if "source_manifest" in context:
        lines.append("来源核验范围：清单中的实际读取文件及 state-only 缺卡前提；复用前运行 verify。哈希不证明语义正确。")
        lines.append("上下文包 SHA-256：" + context.get("package_sha256", ""))
        for source in context["source_manifest"]:
            lines.append(f"- 来源指纹：{source['path']} ({source['bytes']} bytes, SHA-256 {source['sha256']})")
        for source in context.get("omitted_sources", []):
            lines.append(f"- 可选源未纳入或读取失败：{source['path']} ({source['reason']})")

    # v1.1: 使用实际使用的预算比例
    used_ratios = context.get("budget_ratios_used", BUDGET_RATIOS)
    lines.append(f"\n## 组件清单")
    for name, comp in context["components"].items():
        chars = comp.get("chars", 0)
        budget_pct = used_ratios.get(name, 0) * 100
        allocation = "必需，完整保留" if comp.get("required") else f"可选参考权重 {budget_pct:.0f}%"
        lines.append(f"- **{name}**：{chars} 字 ({allocation}) — 来源: {comp.get('source', 'N/A')}")

    lines.append(f"\n## 上下文内容")
    for name, comp in context["components"].items():
        lines.append(f"\n### [{name}]")
        content = comp.get("content", "")
        if name == "character_cards":
            for legacy in comp.get("state_only", []):
                lines.append(f"旧工程兼容：{legacy['name']} 无独立人物卡（{legacy['missing_card']}）；"
                             f"仅使用已读取的 {legacy['source']}，未载明事实保持未知。"
                             "新增人物卡后必须重新选取上下文。")
            for char in comp.get("characters", []):
                lines.append(f"\n**{char['name']}**:")
                if "source" in char:
                    positions = ", ".join(f"{span['start_line']}-{span['end_line']}"
                                          for span in char.get("source_spans", []))
                    lines.append(f"来源：{char['source']}，行 {positions}；选取：{char.get('selection', '')}")
                    for omitted in char.get("omitted_sections", []):
                        lines.append(f"省略可选段：{omitted['heading']}（行 {omitted['start_line']}-{omitted['end_line']}）")
                lines.append(char["content"])
        else:
            lines.append(content)

    return "\n".join(lines)


def generate_brief_context(context: Dict[str, Any]) -> str:
    """生成精简版上下文（本节速记格式）"""
    return _render_brief_context(context)
