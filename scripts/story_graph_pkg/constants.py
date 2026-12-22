"""Constants for story_graph."""

# =========================================================
# 常量
# =========================================================

GRAPH_FILE = "story_graph.json"
ENTITY_INDEX_FILE = "entity_index.json"
CHAPTER_SUMMARY_FILE = "章节摘要.md"
CHARACTER_STATE_FILE = "角色状态.md"
VERSION = "1.1.0"

# 节点类型
NODE_TYPES = {"character", "event", "location", "item", "faction", "secret", "rule"}

# 边类型（关系）
EDGE_TYPES = {
    "owns": "拥有",
    "kills": "杀死",
    "betrays": "背叛",
    "allies": "结盟",
    "loves": "爱慕",
    "hates": "仇恨",
    "mentors": "师徒",
    "rivals": "竞争",
    "belongs_to": "属于",
    "located_at": "位于",
    "reveals": "揭露",
    "causes": "导致",
    "participates_in": "参与",
    "appears_in": "出现于",
}

# Only these edges describe document structure rather than a story assertion.
STRUCTURAL_EDGE_TYPES = {"appears_in"}
EXTRACTOR = "story_graph_candidates_v1"

# Match text *between known entity mentions*. Do not guess new names or infer
# ownership/alliance/rivalry from giving, accompanying, protecting or defeating.
# (between, after target, relation, allowed source types, allowed target types)
RELATION_PATTERNS = [
    (r"杀(?:死|掉|害)?", "", "kills", {"character"}, {"character"}),
    (r"背叛", "", "betrays", {"character", "faction"}, {"character", "faction"}),
    (r"(?:与|和)", r"(?:结盟|联手|联合|合作)", "allies", {"character", "faction"}, {"character", "faction"}),
    (r"爱(?:上|慕)?", "", "loves", {"character"}, {"character"}),
    (r"仇恨", "", "hates", {"character", "faction"}, {"character", "faction"}),
    (r"(?:拜|认)", r"(?:为师|做师傅)", "mentors", {"character"}, {"character"}),
    (r"收", r"为徒", "mentors", {"character"}, {"character"}),
    (r"(?:与|和)", r"(?:竞争|较量|比试|对战)", "rivals", {"character", "faction"}, {"character", "faction"}),
    (r"揭露", "", "reveals", {"character", "faction"}, {"secret", "event"}),
    (r"导致", "", "causes", {"event", "rule"}, {"event"}),
    (r"(?:拥有|持有)", "", "owns", {"character", "faction"}, {"item"}),
    (r"(?:前往|去往|赶到|奔赴|来到|抵达|进入|到达|(?:出现|现身)(?:在|于))",
     "", "located_at", {"character"}, {"location"}),
]
_MODIFIERS = r"(?:(?:并没有|并未|没有|未曾|并非|从未|不曾|是否|可能|打算|准备|试图|已经|曾经|将要|不会|不能|不|没|未|已|曾|将|想|要|会|能)\s*)*"
