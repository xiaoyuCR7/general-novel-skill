# -*- coding: utf-8 -*-
"""rules.py — 禁用词、正则规则、阈值常量与抽象词表。"""

import re

# 一级禁用词（本表是机器禁词的唯一来源；anti-ai-style.md「Gate A/B」一节照此列出，改动需同步）
BANNED_WORDS = [
    "仿佛", "似乎", "不禁", "不由得", "一丝",
    "眼底闪过", "嘴角勾起", "嘴角上扬", "意味深长", "若有所思",
    "不容置疑", "空气仿佛凝固", "时间仿佛静止",
    "众所周知", "值得一提", "不得不说",
]

# 内置短语豁免：禁用词作为固定成语/词组的一部分时不是 AI 口癖。
# 与书籍白名单的短语规则相同：只豁免该短语所在行的对应词命中。
BUILTIN_PHRASE_WHITELIST = frozenset({
    "一丝不苟", "一丝不挂", "一丝不乱", "一丝风", "一丝凉意", "一丝亮光",
})

# 单字「无」只有作独立否定词时才参与否定排比；「无奈/无数/无论…」等复合词不算。
_NEG = r"(?:没有|无(?![奈数论法比限聊意疑非须需辜关所能力线敌双上边穷尽常]))"

# 毒句式（正则模式 + 说明）——叙述域 blocking，对话域 advisory
TOXIC_PATTERNS = [
    (re.compile(r"不是[^。！？\n]{1,30}[，,][^。！？\n]{0,12}而是"), "not-is-comparison", "「不是A，而是B」句式"),
    (re.compile(r"没有[^。！？\n]{1,20}[，,]\s*只有"), "no-only", "「没有X，只有Y」句式"),
    (re.compile(r"这一刻[，,]"), "this-moment", "「这一刻，」起手式"),
    # v2.1 实战漏网句式（blocking）
    # 「没有灯，也没有人」是带「也」的普通并列陈述，不算排比；只抓无连接词的同构连排。
    (re.compile(_NEG + r"[^，,。！？\n]{1,14}[，,]\s*" + _NEG + r"[^。！？\n]{1,14}"),
     "negation-parade", "否定排比（没有X，没有Y连排）"),
    # 「是」须为判断词：排除「可是/只是/总是/还是/于是…」等虚词，以及
    # 「…，不是吗」反问和「不是…就是…」选择句。
    (re.compile(r"(?<![可只总还但于若要或倒老凡硬先像不])是[^。！？\n]{1,20}[，,]\s*(?:而)?"
                r"不是(?![吗么嘛])(?![^。！？\n]{0,12}就是)[^。！？\n]{1,20}"),
     "reverse-not-is", "反序对比（是A，不是B）"),
    (re.compile(r"声音(?:不大|不高|很轻|轻柔|平静|平淡|低)[^。！？\n]{0,20}却"),
     "voice-contrast", "音量反差腔（声音不大…却…）"),
]

# Gate C 心理告知：情绪词表（用于「他很/她很/他感到/她感到+情绪词」匹配）
EMOTION_WORDS = [
    "紧张", "愤怒", "失落", "难过", "开心", "高兴", "悲伤", "害怕", "恐惧", "担忧",
    "焦虑", "兴奋", "激动", "失望", "委屈", "心痛", "心酸", "震惊", "诧异", "惊讶",
    "尴尬", "羞愧", "自责", "愧疚", "感动", "温暖", "寒心", "心寒", "绝望", "无助",
    "孤独", "寂寞", "思念", "想念", "留恋", "不舍", "释然", "坦然", "平静", "冷静",
    "镇定", "慌张", "慌乱", "惊慌", "错愕", "愕然", "释怀", "痛苦", "痛心", "心碎",
    "心急", "焦急", "急躁", "不安", "忐忑", "纠结", "矛盾", "犹豫", "迟疑", "警惕",
    "戒备", "警觉", "怀疑", "猜忌", "嫉妒", "羡慕", "崇拜", "敬佩", "钦佩", "佩服",
    "轻蔑", "鄙视", "不屑", "厌恶", "讨厌", "烦躁", "烦闷", "郁闷", "抑郁", "沉闷",
    "沉重", "轻松", "放松", "舒畅", "畅快", "痛快", "爽快", "欣慰", "欣喜", "狂喜",
    "惊喜", "欢喜", "喜悦", "哀伤", "忧愁", "忧郁", "忧伤", "伤感", "感伤", "惆怅",
    "怅然", "茫然", "迷茫", "彷徨", "无奈", "心虚", "心慌", "心乱", "心冷", "心热",
]

# Gate C 心理告知句式（叙述域候选，需人工确认）
GATE_C_PATTERNS = [
    (re.compile(r"(?:他|她)(?:很|感到)(?:" + "|".join(EMOTION_WORDS) + r")"),
     "心理告知·直接陈述情绪"),
    (re.compile(r"心中(?:涌起|暗道|一惊|一紧|一凉|一喜|一暖|一沉|一凛|一颤|一寒|一动)"),
     "心理告知·心中句式"),
    (re.compile(r"一股[一-鿿㐀-䶿豈-﫿]{1,6}涌上心头"),
     "心理告知·一股X涌上心头"),
]

# Gate G 解释腔/上帝感（叙述域 blocking）——叙述者跳出角色当下解释/剧透/定性
GATE_G_PATTERNS = [
    (re.compile(r"[他她]不知道的是"), "explainer-tone", "「他不知道的是」上帝视角剧透"),
    (re.compile(r"之所以[^。！？\n]{1,24}是因为"), "explainer-tone", "「之所以…是因为」解释因果"),
    (re.compile(r"这意味着"), "explainer-tone", "「这意味着」叙述者定性"),
    (re.compile(r"事实证明"), "explainer-tone", "「事实证明」叙述者裁判"),
]

STYLE_EXEMPT_RULES = frozenset(rule for _, rule, _ in TOXIC_PATTERNS + GATE_G_PATTERNS)

# 工程词泄漏（标题行以外正文不得出现；blocking）。角色在故事内真实阅读/讨论
# 「第X章」文本属例外，用 <!-- 闸口:跳过 --> 或人工判断豁免。
# v3.0 扩展：细纲/情节点/章纲/大纲/读者/作者/本章目标/伏笔/钩子 等元信息词混入正文。
META_LEAK_PATTERNS = [
    (re.compile(r"第[一二三四五六七八九十百千万两0-9]+章"), "meta-leak", "工程词「第X章」入正文"),
    (re.compile(r"上一章|上章|前一章|本章|这一章|下一章"), "meta-leak", "工程词「上/下一章」入正文"),
    (re.compile(r"前文|后文|伏笔|细纲|章纲|大纲"), "meta-leak", "工程词（前文/伏笔/细纲…）入正文"),
    # v3.0 新增元信息词
    # 「钩子」「铺垫」在故事内可以是实物/动作（鱼钩子、铺垫子），只在写作术语语境下判泄漏。
    (re.compile(r"情节点|本章目标|(?:章末|章尾|结尾|悬念|下章|留(?:个|了个|下)?|埋(?:个|了个|下)?)钩子"
                r"|钩子(?:问题|设计|句)|(?:做|作|做好|作为|充分|大量|前期|剧情|情节)铺垫|铺垫(?:剧情|情节|不足|过长)"),
     "meta-leak", "工程词（情节点/本章目标/钩子…）入正文"),
    (re.compile(r"读者(?:们)?(?:会|可能|应该|一定)?(?:觉得|看到|读到|发现)"), "meta-leak",
     "叙述者点名「读者」出戏"),
    (re.compile(r"作者(?:们)?(?:想|要|希望|将|会)?(?:表达|呈现|告诉|描写|刻画)"), "meta-leak",
     "叙述者点名「作者」出戏"),
]

# 拒绝语/AI 助手腔残留（blocking）
REFUSAL_PATTERNS = [
    (re.compile(r"作为(?:一个)?AI|作为人工智能|作为语言模型"), "refusal-tone", "AI 助手身份残留"),
    (re.compile(r"我无法(?:继续|提供|完成)|很抱歉[^。！？\n]{0,12}无法"), "refusal-tone", "拒绝语残留"),
]

# 抽象总结复读（advisory，密度型）：模板化拔高
ABSTRACT_SUMMARY_PATTERNS = [
    re.compile(r"这一刻[，,]?[^\n。！？!?]{0,24}(?:终于|才)(?:明白|意识到)"),
    re.compile(r"从这一刻开始"),
    re.compile(r"(?:命运|宿命)[^\n。！？!?]{0,28}(?:齿轮|棋局|獠牙|改写|推向|安排)"),
    re.compile(r"早已[^\n。！？!?]{0,8}(?:布好|安排好)"),
    re.compile(r"前所未有的(?:决意|清醒|勇气|力量|恐惧|平静|信念)"),
    re.compile(r"(?:反击|复仇|战争|较量|故事|命运)[^\n。！？!?]{0,12}才刚刚开始"),
    re.compile(r"(?:新的开始|全新的开始)"),
]
ABSTRACT_MIN_HITS = 3
ABSTRACT_PER_KILO = 4.0

# 预告式收尾 / 章尾状态总结（文末窗口 blocking）
TRAILER_ENDING_PATTERNS = [
    (re.compile(r"(?:没人|没有人)知道"), "trailer-ending", "预告式收尾「没人知道…」"),
    (re.compile(r"才刚刚开始|正要开始|即将开始"), "trailer-ending", "预告式收尾「才刚刚开始」"),
    (re.compile(r"即将拉开|拉开序幕"), "trailer-ending", "预告式收尾「拉开序幕」"),
    (re.compile(r"正朝着[^\n。！？!?]{0,20}(?:压|逼|走)"), "trailer-ending", "预告式收尾「正朝着…压过去」"),
]
TRAILER_SUMMARY_PATTERNS = [
    (re.compile(r"这一夜注定"), "trailer-summary", "章尾状态总结「这一夜注定」"),
    (re.compile(r"这一切都结束了|一切尘埃落定"), "trailer-summary", "章尾状态总结「尘埃落定」"),
    (re.compile(r"新的人生|新的篇章|新的旅程|踏上新的"), "trailer-summary", "章尾状态总结「新的人生」"),
    (re.compile(r"命运的齿轮"), "trailer-summary", "章尾状态总结「命运的齿轮」"),
]

# 微动作复读（advisory，密度型）：V了下/了一下 式轻量补语高密度 = 删减过头的电报体指纹
MICRO_TIC_PATTERN = re.compile(r"了(?:[一两三几半])?[下阵圈道声眼口气会]")
MICRO_TIC_MIN_HITS = 5
MICRO_TIC_PER_KILO = 6.0

# 监控摄像头式动作清单（advisory）：同段连续摆放通用动作动词，缺视角温度
ACTION_LIST_VERBS = re.compile(
    r"伸手|抬手|探手|拿起|拿过|取出|取过|掏出|摸出|抓起|攥住|握住|捏住|按住|"
    r"推开|拉开|打开|关上|放下|递给|挑开|掀开|扯开|拧开|倒出|端起|转身|回头|"
    r"抬头|低头|弯腰|俯身|走到|走向|坐下|站起|看向|看着|盯着|扫过")
ACTION_LIST_MIN_HITS = 5
ACTION_LIST_MIN_SEPARATORS = 4

# 比喻密度（advisory）：叙述里比喻标记成片复现
METAPHOR_PATTERN = re.compile(r"好像|仿佛|如同|宛如|犹如|好似|似的|像是?")
METAPHOR_PER_KILO = 5.0
METAPHOR_MIN_HITS = 4

# v3.0 套词密度（advisory）：15 个比喻套词的段落密度
FORMULA_WORDS = ["仿佛", "似乎", "宛如", "犹如", "好似", "恍若", "如同",
                 "好像", "像是", "似的", "不禁", "不由得", "一丝",
                 "悄然而至", "油然而生", "呼之欲出"]
FORMULA_PER_KILO = 8.0
FORMULA_MIN_HITS = 6

# v3.0 段落级微动作复读（段内「了下/了一下」≥3 次）
MICRO_TIC_PARA_PATTERN = MICRO_TIC_PATTERN
MICRO_TIC_PARA_MIN = 3

# v3.0 段落级抽象总结复读（段内关键词 ≥2 个）
ABSTRACT_SUMMARY_KEYWORDS = ["命运", "齿轮", "才刚刚开始", "一切", "注定",
                             "宿命", "棋局", "獠牙", "改写", "安排",
                             "早已", "布好", "安排好", "前所未有"]
ABSTRACT_SUMMARY_PARA_MIN = 2

# v3.0 解释链密度（连续 ≥3 句含因果/解释标记）
CAUSAL_MARKERS_RE = re.compile(
    r"因为|所以|由于|因此|于是|之所以|是因为|这意味着|这说明|"
    r"可见|毕竟|事实上|实际上|显然|换句话说|也就是说|原来|"
    r"他不知道的是|她不知道的是")
CAUSAL_CHAIN_MIN = 3

# v3.0 监控动作清单（连续 ≥3 句「主语+动词」同一句式开头）
# 主语指代：他/她/它/这/那/我/你 + 通用动词
SUBJ_VERB_RE = re.compile(
    r"^(他|她|它|这|那|我|你|其)[^。！？\n]{0,6}(伸手|抬手|探手|拿起|拿过|取出|掏出|"
    r"抓起|攥住|握住|按住|推开|拉开|打开|关上|放下|转身|回头|抬头|低头|"
    r"弯腰|俯身|走到|走向|坐下|站起|看向|看着|盯着|扫过|点|摇|笑|说)")
ACTION_LIST_SENT_MIN = 3

# v3.0 引号强调滥用（同一自然段内引号内容 ≥4 个且非对话）
QUOTE_EMPHASIS_PARA_RE = re.compile(r"[「\"\u201c][^」\"\u201d\n]{1,8}[」\"\u201d]")
QUOTE_EMPHASIS_PARA_MIN = 4

# 解释链密度（advisory）：叙述者判断链聚集
REASONING_PATTERN = re.compile(
    r"[他她]知道|[他她]明白|[他她]意识到|这说明|这意味着|可见|毕竟|事实上|实际上|"
    r"显然|不可否认|换句话说|也就是说|原来")
REASONING_PER_KILO = 4.0
REASONING_MIN_HITS = 4

# 引号强调（advisory）：叙述里 1-4 字短词加引号强调（对话行豁免）
QUOTE_EMPHASIS_RE = re.compile(r"[「\"\u201c][^」\"\u201d\n]{1,4}[」\"\u201d]")
QUOTE_EMPHASIS_MIN_HITS = 3
QUOTE_EMPHASIS_PER_KILO = 3.0
DIALOGUE_TAG_RE = re.compile(r"[说问喊道答叫骂吼哭笑嘟囔嘀咕吩咐解释回应接道]{1,2}[：:]?$")

# 全文对话标签提取：引号前「他沉声道：」与引号后「」她淡淡地说。两种位置。
# 普通「说/问/道」是标记说话人的工具，可重复使用；只有带固定语气修饰的公式化标签
# （沉声道/淡淡地说…）成片出现才算 AI 腔信号。
_TAG_CHUNK = r"([^。！？…\n\u201c\u201d「」\"，,：:]{1,10})"
TAG_BEFORE_QUOTE_RE = re.compile(
    r"(?:^|[。！？…\n\u201d」\"])[ \t]*" + _TAG_CHUNK + r"[：:，,][ \t]*[\u201c「\"]")
TAG_AFTER_QUOTE_RE = re.compile(r"[\u201d」\"][ \t]*" + _TAG_CHUNK + r"(?=[。，,\n]|$)")
TAG_VERB_END_RE = re.compile(r"(?:说道|问道|答道|喊道|笑道|叫道|吼道|骂道|开口|说|问|道|喊|答)$")
FORMULA_TAG_RE = re.compile(
    r"(?:沉声|冷声|淡淡|冷冷|缓缓|轻声|低声|柔声|厉声|幽幽|平静|淡然)(?:地)?"
    r"(?:说道|问道|开口|说|问|道)$")
FORMULA_TAG_MIN_HITS = 4
FORMULA_TAG_PER_KILO = 2.0

# 无「而」的否定对比（advisory，密度型）：「不是A，是B」单用是自然口语，成片才是腔调
BARE_CONTRAST_PATTERN = re.compile(
    r"(?<![是要莫可岂])不是[^，,。！？\n]{1,16}[，,]\s*(?:而)?是[^。！？\n]{1,16}")
BARE_CONTRAST_MIN_HITS = 3
BARE_CONTRAST_PER_KILO = 1.5

# 叙述者点评（advisory，密度型）：戏已经演完，叙述者再跳出来替读者总结、归纳或点题
NARRATOR_GLOSS_PATTERNS = [
    re.compile(r"(?:^|[。！？\n])\s*(?:就是这个了|说白了|说到底|归根结底|这就是|这便是|原来如此)"),
    re.compile(r"[他她](?:[^。！？\n]{0,8})才(?:明白|转过弯来?|反应过来|想明白|回过味来?|意识到)"),
    re.compile(r"从来(?:不|都|没|只)[^。！？\n]{1,14}[。！？]"),
    re.compile(r"(?:只管|只认|只看)[^，,。！？\n]{1,12}[，,][^。！？\n]{0,6}不(?:管|认|看|问)"),
    re.compile(r"(?:等于|也就是|换句话说|说明)(?:说)?[^。！？\n]{2,20}[。！？]"),
]
NARRATOR_GLOSS_MIN_HITS = 4
NARRATOR_GLOSS_PER_KILO = 1.5

# 一行一段（advisory）：叙述被切成大量极短段落，含单独成行的读数、感叹和点题句
ONE_LINE_PARA_MAX_CHARS = 12
ONE_LINE_PARA_MIN_HITS = 8
ONE_LINE_PARA_RATIO = 0.30

# 身体反应套词（advisory，密度型）：把「心理告知」机械外化后最常见的替代品
BODY_CLICHE_PATTERN = re.compile(
    r"指节(?:发白|泛白)|喉结(?:上下)?(?:滚动|滚了滚|动了动)"
    r"|瞳孔(?:骤然|猛地|微微)?(?:骤缩|一缩|微缩|猛缩|收缩)"
    r"|深吸(?:了)?一口气|倒吸(?:了)?一口(?:凉|冷)气|[攥握](?:紧)?(?:了)?拳头|呼吸一滞"
    r"|心跳漏了一拍|心脏漏跳|眸[色光](?:一沉|微沉|一暗)|眼神一凛|[脊后]背发凉|头皮发麻"
    r"|冷汗(?:直流|涔涔|顺着)")
BODY_CLICHE_MIN_HITS = 3
BODY_CLICHE_PER_KILO = 1.5

# 高压动作副词套词（advisory，密度型）：紧张/惊悚/打斗场景高频 AI 副词扎堆
TENSION_ADVERB_PATTERN = re.compile(
    r"猛地|死死(?:地)?|骤然|赫然|瞬间|下意识(?:地)?|浑身一震|脸色(?:大变|骤变|一变|惨白)"
)
TENSION_ADVERB_MIN_HITS = 5
TENSION_ADVERB_PER_KILO = 2.5

# 碎句号（advisory）：连续 ≥N 个叙述短句（每句可见字数 ≤M）无呼吸
STUTTER_MIN_RUN = 6
STUTTER_MAX_SENT = 8

# 长段落（advisory）：单段字符数超阈值
LONG_PARA_CHARS = 200

# 复读句（advisory）：≥8 字的相同叙述句出现 ≥3 次
REPEAT_MIN_LEN = 8
REPEAT_MIN_COUNT = 3

# 引号识别（对话域 vs 叙述域）
QUOTE_RE = re.compile(r'"[^"\n]*"|「[^」\n]*」|\u201c[^\u201d\n]*\u201d')

# Gate F 结尾升华：总结性语句片段
SUBLIMATION_PHRASES = [
    "这次经历", "他知道", "这一刻", "这一切", "成长了", "明白了",
    "让他明白", "让她明白", "让他懂得", "让她懂得", "从此",
    "他终于明白", "她终于明白", "他终于懂了", "她终于懂了",
    "他意识到", "她意识到", "他懂得", "她懂得", "这一切都",
]
SUMMARY_WORDS = ["明白", "懂得", "成长", "意识到", "感受", "体会", "改变", "意义",
                 "价值", "终于", "从此", "蜕变", "释怀"]
ACTION_WORDS = ["走", "说", "看", "拿", "放下", "转身", "推", "拉", "笑", "哭",
                "点头", "摇头", "站", "坐", "跑", "跳", "打", "踢", "挥", "握",
                "抬", "推开门", "走出", "坐下", "起身", "闭上眼", "深吸"]

CJK_RE = re.compile(r"[一-鿿㐀-䶿豈-﫿]")

SKIP_MARKER = "<!-- 闸口:跳过 -->"



# 现代职场/工程抽象词泄漏检测（历史/古风/奇幻题材可选 advisory；对话域豁免）
ABSTRACT_WORD_PATTERNS = (
    "闭环", "机制", "协同", "痛点", "模型", "架构",
    "赋能", "抓手", "颗粒度", "底层逻辑", "方法论", "复盘",
)
_ABSTRACT_WORD_RE = re.compile("|".join(re.escape(w) for w in ABSTRACT_WORD_PATTERNS))



# ============================================================
# v3.2 增强：20种AI模式整合检测 + 段落重复度 + 跳过密度 + 退化指纹
# ============================================================

# --- 过渡词模板化检测 ---
TRANSITION_TIC_WORDS = [
    "然而", "不过", "但是", "与此同时", "就在这时",
    "话分两头", "另一边", "与此同时", "殊不知", "岂不知",
]
TRANSITION_TIC_PER_KILO = 5.0
TRANSITION_TIC_MIN_HITS = 4

# --- 信息倾倒检测 ---
INFO_DUMP_PATTERN = re.compile(
    r"(?:共.{1,6}大境界|分.{1,4}层|共有.{1,6}种|总计.{1,6}|"
    r"分别是.{10,}|依次为.{10,}|第一.{2,8}第二.{2,8}第三)"
)

# --- 巧合推进检测 ---
COINCIDENCE_PATTERN = re.compile(
    r"(?:恰好|凑巧|正好|偏偏|无独有偶|机缘巧合|就在此时|"
    r"恰在此时|恰巧|赶巧)"
)
COINCIDENCE_PER_KILO = 3.0
COINCIDENCE_MIN_HITS = 3

# --- 静态描写检测（无动作推进的纯描写段） ---
STATIC_DESC_PATTERN = re.compile(
    r"(?:天空|大地|山川|河流|建筑|街道|氛围|气息|光影|色彩)"
)
STATIC_DESC_MIN_CHARS = 150
STATIC_DESC_ACTION_RATIO = 0.1  # 动作词占比 < 10% 判为静态

# --- 句长单调检测 ---
SENT_LEN_MONOTONY_WINDOW = 10  # 连续10句句长方差 < 5 判为单调

# --- 低连接密度检测（叙述域） ---
# 只把有语义作用的指代、时序、转折、因果和承接词当作连接信号；不鼓励为过闸口
# 全局塞连接词。较长句本身也可形成句群，因此单独计为连接信号。
CONNECTIVE_PATTERN = re.compile(
    r"因此|所以|因为|由于|于是|随后|接着|等到|直到|当[^，。！？]{0,8}时|"
    r"虽然|尽管|但是|然而|不过|却|仍|才|就|又|便|已经|仍然|"
    r"这(?:时|才|让|使)|那(?:时|一刻)|其(?:后|中)|他(?:才|又|便)|她(?:才|又|便)"
)
LOW_CONNECTIVE_SHORT_RUN = 7
LOW_CONNECTIVE_MIN_NARRATION = 220
LOW_CONNECTIVE_MIN_SENTENCES = 10
LOW_CONNECTIVE_LONG_SENTENCE = 18
LOW_CONNECTIVE_SIGNAL_RATIO = 0.30


# 「没有X，只有Y」抽象情绪/概念词表（命中则保持 blocking，否则降级 advisory）
NO_ONLY_ABSTRACT_RE = re.compile(
    r"(?:怨恨|退路|恐惧|平静|怜悯|温情|希望|绝望|答案|意义|情感|情绪|"
    r"犹豫|波澜|温度|灵魂|生机|尽头|选择|余地|错觉|伪装|修饰|安慰|"
    r"怜惜|愧疚|慌乱|惧意|杀意|暖意|寒意|善意|恶意|怒意|悔意|痛楚|"
    r"退缩|妥协|怜爱|同情|慈悲|救赎|宽恕|恨意|执念|念想|牵挂|顾虑|"
    r"防备|戒心|破绽|退意|惧色|动摇|松动|波折|奇迹|侥幸|幻想|退让)"
)

# 中文正文混用英文直引号（"..." 内含汉字）
EN_STRAIGHT_QUOTE_RE = re.compile(r'"[^"\n]*[\u4e00-\u9fff][^"\n]*"')


def classify_no_only_severity(text, start, end):
    """区分抽象情绪对照（blocking）与具象事实/感官对照（advisory）。"""
    clause_end = len(text)
    for sep in ("。", "！", "？", "!", "?", "\n"):
        pos = text.find(sep, end)
        if pos != -1 and pos < clause_end:
            clause_end = pos
    clause = text[start:min(clause_end, end + 24)]
    return "blocking" if NO_ONLY_ABSTRACT_RE.search(clause) else "advisory"
