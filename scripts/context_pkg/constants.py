# -*- coding: utf-8 -*-
"""constants.py — 长篇上下文管理器常量、默认预算与阶段配置。"""

import re
from typing import Any, Dict

# =========================================================
# 从 config.py 导入（带 fallback）
# =========================================================
try:
    from config import CONTEXT_STAGES, DEFAULT_MAX_CONTEXT_CHARS, DEFAULT_RECENT_CHAPTERS
except ImportError:
    CONTEXT_STAGES = None  # 使用内置默认
    DEFAULT_MAX_CONTEXT_CHARS = 8000
    DEFAULT_RECENT_CHAPTERS = 10

# =========================================================
# 常量
# =========================================================

VERSION = "1.1.0"

# 上下文预算默认值（字符数）
DEFAULT_MAX_CHARS = DEFAULT_MAX_CONTEXT_CHARS

# 各组件预算分配比例（静态默认值，无动态阶段时使用）
BUDGET_RATIOS = {
    "chapter_brief": 0.15,      # 章纲
    "character_cards": 0.20,    # 人物卡
    "recent_summaries": 0.25,   # 近章摘要
    "foreshadowing": 0.15,      # 伏笔台账
    "rhythm_quota": 0.05,       # 节奏配额
    "outline_anchor": 0.10,     # 大纲锚点
    "style_anchor": 0.05,       # 文风锚
    "entity_context": 0.05,     # 实体上下文
}

# 内置动态阶段配置（与 config.py CONTEXT_STAGES 保持一致；v7.0 补全组件）
_FALLBACK_CONTEXT_STAGES = {
    "opening": {
        "range": (0.0, 0.05),
        "ratios": {
            "chapter_brief": 0.18,
            "character_cards": 0.25,
            "recent_summaries": 0.10,
            "foreshadowing": 0.08,
            "rhythm_quota": 0.08,
            "outline_anchor": 0.05,
            "entity_context": 0.03,
            "character_state": 0.10,
            "world_setting": 0.08,
            "style_anchor": 0.05,
        },
    },
    "development": {
        "range": (0.05, 0.30),
        "ratios": {
            "chapter_brief": 0.12,
            "character_cards": 0.16,
            "recent_summaries": 0.20,
            "foreshadowing": 0.13,
            "rhythm_quota": 0.10,
            "outline_anchor": 0.06,
            "entity_context": 0.05,
            "character_state": 0.08,
            "world_setting": 0.05,
            "style_anchor": 0.05,
        },
    },
    "deepwater": {
        "range": (0.30, 0.75),
        "ratios": {
            "chapter_brief": 0.10,
            "character_cards": 0.12,
            "recent_summaries": 0.25,
            "foreshadowing": 0.18,
            "rhythm_quota": 0.08,
            "outline_anchor": 0.06,
            "entity_context": 0.06,
            "character_state": 0.07,
            "world_setting": 0.05,
            "style_anchor": 0.03,
        },
    },
    "finale": {
        "range": (0.75, 1.0),
        "ratios": {
            "chapter_brief": 0.08,
            "character_cards": 0.08,
            "recent_summaries": 0.16,
            "foreshadowing": 0.30,
            "rhythm_quota": 0.08,
            "outline_anchor": 0.06,
            "entity_context": 0.04,
            "character_state": 0.06,
            "world_setting": 0.04,
            "style_anchor": 0.03,
            "milestone": 0.07,       # 里程碑（终局储备）
        },
    },
}

# 阶段中文名与策略说明
STAGE_LABELS = {
    "opening": "开篇",
    "development": "发展",
    "deepwater": "深水",
    "finale": "收束",
}

STAGE_STRATEGIES = {
    "opening": (
        "开篇阶段：重点建立角色形象与世界观基调。"
        "加大人物卡和文风锚比例，近章摘要较少。"
        "确保前几章的一致性，为全书奠定基调。"
    ),
    "development": (
        "发展阶段：进入主线，伏笔开始铺设。"
        "均衡分配各项组件，节奏配额适当提升。"
        "关注角色关系发展与情节推进。"
    ),
    "deepwater": (
        "深水阶段：情节复杂度最高，伏笔大量堆积。"
        "近章摘要权重最大，伏笔追踪比例提高。"
        "需要精确追踪角色状态和伏笔线索。"
    ),
    "finale": (
        "收束阶段：全力回收伏笔，推进结局。"
        "伏笔信息量最大，额外加载终局储备（里程碑组件）。"
        "从总纲中提取终局相关段落辅助收束。"
    ),
}

# 压缩阈值（超过此字数的摘要需压缩）
COMPRESS_THRESHOLD = 500

_CARD_FIELDS = re.compile(
    r"基本信息|身份|职业|姓名|年龄|性格|稳定事实|不变量|动机|目标|底线|恐惧|软肋|"
    r"知识|知情|声线|口癖|口头禅|语气|能力|关系|禁忌|原则|价值观")

TIMELINE_RECENT_CHAPTERS = 10
_TIMELINE_ROW_RE = re.compile(r"^\s*\|\s*第\s*(\d+)\s*章\s*\|")
# 约定列写了这些词，表示该行的约定/期限已经了结，不再是后文的硬约束。
_TIMELINE_SETTLED_RE = re.compile(r"已兑现|已结清|已了结|已作废|已取代|已失效|已到期")
_TIMELINE_EMPTY_CELLS = {"", "无", "-", "—", "–", "/", "N/A", "n/a", "暂无"}
