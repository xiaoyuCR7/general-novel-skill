# -*- coding: utf-8 -*-
"""constants.py — 智能内容扩充引擎常量、词表与策略配置。"""

VERSION = "2.0.0"

# 对话引号模式
QUOTE_PATTERN = r'[「"「][^」"」]*[」"」]'

# 场景/环境关键词
SCENE_KEYWORDS = [
    "天空", "阳光", "月光", "风", "雨", "雪", "雾", "云",
    "街道", "房间", "大厅", "走廊", "庭院", "城门", "山林",
    "气味", "声音", "温度", "光线", "影子",
]

# 动作/冲突关键词
ACTION_KEYWORDS = [
    "拳", "剑", "刀", "掌", "踢", "挡", "闪", "冲", "劈",
    "挡住", "闪避", "攻击", "防御", "反击", "爆发",
]

# 心理/情绪关键词
PSYCH_KEYWORDS = [
    "想", "觉得", "认为", "怀疑", "犹豫", "纠结",
    "心中", "内心", "脑海", "念头", "思绪",
]

# 过渡标记
TRANSITION_MARKERS = ["忽然", "突然", "此时", "此刻", "与此同时", "另一边", "转瞬间"]

# 世界观/设定关键词
WORLDBUILDING_KEYWORDS = [
    "宗门", "家族", "帝国", "王朝", "势力", "门派", "修炼", "境界",
    "功法", "武技", "法术", "灵气", "灵力", "真元", "真气",
    "大陆", "地域", "山脉", "河流", "城池", "秘境", "遗迹",
    "百年", "千年", "上古", "远古", "传说", "神话",
    "规则", "法则", "禁制", "阵法", "契约", "血脉",
]

# 伏笔/悬念关键词
FORESHADOWING_KEYWORDS = [
    "似乎", "仿佛", "隐约", "好像", "隐隐", "莫名",
    "不对劲", "不寻常", "奇怪", "异常", "蹊跷",
    "秘密", "隐藏", "暗中", "背后", "真相",
    "总有一天", "将来", "日后", "以后", "届时",
]

# 感官关键词（按感官分类）
SENSE_KEYWORDS = {
    "visual": ["看", "望", "凝视", "注视", "目光", "视线", "颜色", "光", "影", "亮", "暗"],
    "auditory": ["听", "声音", "声响", "轰鸣", "低语", "尖叫", "沉默", "寂静", "回响"],
    "olfactory": ["气味", "香味", "臭味", "芬芳", "刺鼻", "清香", "腥臭", "气息"],
    "gustatory": ["味道", "苦涩", "甘甜", "辛辣", "酸味", "咸味", "口感"],
    "tactile": ["触摸", "触感", "冰冷", "滚烫", "柔软", "坚硬", "粗糙", "光滑", "疼痛", "发麻"],
}

# 段落最小长度（低于此值可能需要扩充）
MIN_PARAGRAPH_LENGTH = 30

# 对话占比下限（低于此值建议扩充对话）
MIN_DIALOGUE_RATIO = 0.20

# 对话占比上限
MAX_DIALOGUE_RATIO = 0.55

# 章节类型定义
CHAPTER_TYPES = [
    "battle",      # 战斗型
    "emotional",   # 情感型
    "transition",  # 过渡型
    "suspense",    # 悬疑型
    "worldbuilding",  # 世界观型
]

# 策略代码与中文名映射
STRATEGY_NAMES = {
    "scene_expansion": "场景扩充",
    "dialogue_enrichment": "对话丰富",
    "psychological_depth": "心理深度",
    "action_detail": "动作细节",
    "transition_smoothing": "过渡润滑",
    "worldbuilding": "世界观植入",
    "foreshadowing": "伏笔埋设",
    "synesthesia": "感官通感",
}

# 策略冲突矩阵：冲突的策略对不能同时为主策略
STRATEGY_CONFLICTS = {
    "action_detail": {"transition_smoothing", "dialogue_enrichment"},
    "transition_smoothing": {"action_detail", "psychological_depth"},
    "dialogue_enrichment": {"action_detail", "synesthesia"},
    "psychological_depth": {"transition_smoothing", "worldbuilding"},
    "worldbuilding": {"psychological_depth", "action_detail"},
    "foreshadowing": set(),  # 伏笔可与任何策略搭配（作为辅助）
    "scene_expansion": set(),  # 场景百搭
    "synesthesia": {"dialogue_enrichment"},  # 通感和纯对话丰富有重叠
}

# 策略基础优先级（不同章节类型下的基础权重）
BASE_PRIORITY_BY_TYPE = {
    "battle": {
        "action_detail": 5, "scene_expansion": 3, "synesthesia": 3,
        "psychological_depth": 2, "foreshadowing": 1, "dialogue_enrichment": 1,
        "worldbuilding": 1, "transition_smoothing": 1,
    },
    "emotional": {
        "psychological_depth": 5, "dialogue_enrichment": 4, "synesthesia": 3,
        "scene_expansion": 2, "foreshadowing": 2, "action_detail": 1,
        "worldbuilding": 1, "transition_smoothing": 1,
    },
    "transition": {
        "transition_smoothing": 5, "worldbuilding": 3, "scene_expansion": 3,
        "foreshadowing": 3, "dialogue_enrichment": 2, "psychological_depth": 2,
        "synesthesia": 1, "action_detail": 1,
    },
    "suspense": {
        "foreshadowing": 5, "psychological_depth": 4, "scene_expansion": 3,
        "synesthesia": 3, "dialogue_enrichment": 2, "worldbuilding": 2,
        "action_detail": 1, "transition_smoothing": 2,
    },
    "worldbuilding": {
        "worldbuilding": 5, "scene_expansion": 4, "foreshadowing": 3,
        "dialogue_enrichment": 2, "transition_smoothing": 2, "synesthesia": 2,
        "psychological_depth": 1, "action_detail": 1,
    },
}

# 每种策略的预估增字效率（单位字/建议条数）
EXPANSION_EFFICIENCY = {
    "scene_expansion": 150,
    "dialogue_enrichment": 200,
    "psychological_depth": 120,
    "action_detail": 180,
    "transition_smoothing": 80,
    "worldbuilding": 150,
    "foreshadowing": 60,
    "synesthesia": 100,
}
