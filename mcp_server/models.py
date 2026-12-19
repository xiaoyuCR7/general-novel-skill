"""
general-novel-skill MCP Server — Pydantic 输入模型与响应格式枚举
"""

from typing import Optional, List
from enum import Enum
from pydantic import BaseModel, Field, ConfigDict


class ResponseFormat(str, Enum):
    """输出格式"""
    MARKDOWN = "markdown"
    JSON = "json"

# ============ 输入模型定义 ============

class CheckTextInput(BaseModel):
    """文本检查输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    file_path: str = Field(..., description="要检查的文本文件路径")
    min_chars: int = Field(default=2000, description="最小字数要求", ge=0)
    max_chars: int = Field(default=3500, description="最大字数要求", ge=0)
    ledger: Optional[str] = Field(default=None, description="伏笔台账文件路径")
    current_chapter: Optional[int] = Field(default=None, description="当前章节号", ge=1)
    gate_report: bool = Field(default=False, description="是否生成门禁报告")
    deslop: bool = Field(default=False, description="是否启用去AI味模式")
    plain_text: bool = Field(default=False, description="按纯文本检查标题/Markdown残留")
    max_avg_para: Optional[int] = Field(default=None, description="均段字数上限（如短篇传 42）", ge=1)
    check_abstract_words: bool = Field(default=False, description="是否启用现代抽象词泄漏扫描（对话域豁免）")

class StyleFingerprintInput(BaseModel):
    """文风指纹输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(default="extract", description="操作: extract/compare", pattern="^(extract|compare)$")
    files: Optional[List[str]] = Field(default=None, description="extract 必填：样章文件路径列表")
    current: Optional[str] = Field(default=None, description="compare 必填：当前章指纹路径")
    anchor: Optional[str] = Field(default=None, description="compare 必填：文风锚路径")
    output: Optional[str] = Field(default=None, description="extract 输出文件路径")
    title: Optional[str] = Field(default=None, description="书籍/样本名称")
    tolerance: Optional[float] = Field(default=None, description="偏离容差", gt=0)

class RhythmGuardInput(BaseModel):
    """节奏守卫输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    quota_file: str = Field(..., description="节奏配额文件路径（--quota）")
    chapter_file: Optional[str] = Field(default=None, description="章节文件路径")
    chapter: Optional[int] = Field(default=None, description="当前章节号", ge=1)
    declare: Optional[str] = Field(default=None, description="声明，如 '-,world_painting,中'")
    plan_dir: Optional[str] = Field(default=None, description="批量章纲目录（只读预检）")
    gate_state: bool = Field(default=False, description="写入门禁状态文件")

class DeconstructInput(BaseModel):
    """拆文分析输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(default="stats", description="操作: stats/structure/rhythm/fingerprint",
                        pattern="^(stats|structure|rhythm|fingerprint)$")
    files: Optional[List[str]] = Field(default=None, description="要拆解的文件列表")
    file_path: Optional[str] = Field(default=None, description="单个待拆解文件路径")
    output_dir: Optional[str] = Field(default=None, description="输出路径")
    title: Optional[str] = Field(default=None, description="fingerprint 名称")
    tolerance: Optional[float] = Field(default=None, description="fingerprint 容差", gt=0)

class OutlineAnchorInput(BaseModel):
    """大纲锚点输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: init/inject/check/advance/status",
                        pattern="^(init|inject|check|advance|status)$")
    book_dir: str = Field(..., description="书籍工程目录路径")
    chapter: Optional[int] = Field(default=None, description="章节号", ge=1)
    quota: Optional[str] = Field(default=None, description="配额类型 A/B/C")
    total: Optional[int] = Field(default=None, description="init 必填：总章数", ge=1)
    volumes: Optional[int] = Field(default=None, description="init 必填：总卷数", ge=1)
    output: Optional[str] = Field(default=None, description="inject 输出文件")
    last_c_chapter: Optional[int] = Field(default=None, description="check 上次 C 配额章号", ge=0)
    volume_end: bool = Field(default=False, description="advance 是否卷末")
    as_json: bool = Field(default=False, description="status 输出 JSON")

class EventMatrixInput(BaseModel):
    """事件矩阵输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: recommend/record/status", pattern="^(recommend|record|status)$")
    book_dir: str = Field(..., description="书籍工程目录路径")
    event_type: Optional[str] = Field(default=None, description="事件类型（--event）")
    chapter: Optional[int] = Field(default=None, description="章节号", ge=1)
    gear: Optional[str] = Field(default=None, description="节奏档位")

class EntityIndexInput(BaseModel):
    """实体索引输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: build/query/semantic", pattern="^(build|query|semantic)$")
    book_dir: str = Field(..., description="书籍工程目录路径")
    query: Optional[str] = Field(default=None, description="查询实体名（query/semantic操作）")

class StoryGraphInput(BaseModel):
    """知识图谱输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: build/query/cascade/impact/export/status/update",
                        pattern="^(build|query|cascade|impact|export|status|update)$")
    book_dir: str = Field(..., description="书籍工程目录路径")
    node: Optional[str] = Field(default=None, description="节点名称")
    chapter: Optional[int] = Field(default=None, description="update 或 impact 的章节号", ge=1)
    from_chapter: Optional[int] = Field(default=None, description="cascade 起始章节", ge=1)
    description: Optional[str] = Field(default=None, description="cascade 改纲说明")
    output: Optional[str] = Field(default=None, description="export 输出文件")
    depth: int = Field(default=1, description="query 查询深度", ge=1)
    from_scratch: bool = Field(default=False, description="build 是否从头重建")

class ResearchInput(BaseModel):
    """联网调研输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: keywords/gaps/store/plan", pattern="^(keywords|gaps|store|plan)$")
    book_dir: Optional[str] = Field(default=None, description="书籍工程目录路径（gaps/store/plan必填）")
    genre: Optional[str] = Field(default=None, description="题材（keywords操作）")
    topic: Optional[str] = Field(default=None, description="调研主题（keywords操作）")
    dimension: Optional[str] = Field(default=None, description="store 必填：调研维度")
    source: Optional[str] = Field(default=None, description="store 来源说明")
    source_file: Optional[str] = Field(default=None, description="store 来源文件")
    url: Optional[str] = Field(default=None, description="store 来源 URL")
    depth: Optional[int] = Field(default=None, description="plan 深度", ge=1)
    as_json: bool = Field(default=False, description="JSON 输出")

class StyleLibraryInput(BaseModel):
    """风格库输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: import/search/apply/delete/list",
                        pattern="^(import|search|apply|delete|list)$")
    book_dir: Optional[str] = Field(default=None, description="源书目录（import操作）")
    name: Optional[str] = Field(default=None, description="风格名称（import操作）")
    genre: Optional[str] = Field(default=None, description="题材（import/search操作）")
    tags: Optional[str] = Field(default=None, description="逗号分隔标签（import操作）")
    tag: Optional[str] = Field(default=None, description="单个搜索标签（search操作）")
    keyword: Optional[str] = Field(default=None, description="关键词（search操作）")
    notes: Optional[str] = Field(default=None, description="备注（import操作）")
    style_id: Optional[str] = Field(default=None, description="风格ID（apply/delete操作）")
    target: Optional[str] = Field(default=None, description="目标书目录（apply操作）")
    force: bool = Field(default=False, description="强制删除（delete操作）")

class ContentExpanderInput(BaseModel):
    """内容扩充输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(default="analyze", description="操作: analyze/suggest/priority/expand",
                        pattern="^(analyze|suggest|priority|expand)$")
    file_path: str = Field(..., description="待分析或扩充的章节文件路径")
    target: Optional[int] = Field(default=None, description="目标字数（--target）", ge=1)
    expand_type: Optional[str] = Field(default=None, description="扩充维度（--type）")
    strategy: Optional[str] = Field(default=None, description="suggest 必填：扩充策略")
    num: Optional[int] = Field(default=None, description="suggest 建议条数", ge=1)
    output: Optional[str] = Field(default=None, description="输出文件路径")
    as_json: bool = Field(default=False, description="JSON 输出")

class ContextManagerInput(BaseModel):
    """上下文管理输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="select: 本章上下文；compact: 返回第1章至当前章的压缩摘要，不写回", pattern="^(select|compact)$")
    chapter: int = Field(..., description="当前章节号", ge=1)
    book_dir: str = Field(..., description="书籍工程目录路径")

class NovelFlowInput(BaseModel):
    """小说流程输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: status/prepare/write/daily/revise/report/unlock/snapshots",
                        pattern="^(status|prepare|write|daily|revise|report|unlock|snapshots)$")
    book_dir: str = Field(..., description="书籍工程目录路径")
    chapter: Optional[int] = Field(default=None, description="prepare/write 必填：章节号", ge=1)
    chapters: Optional[int] = Field(default=None, description="daily 章节数", ge=1)
    quota: Optional[str] = Field(default=None, description="配额声明")
    from_chapter: Optional[int] = Field(default=None, description="revise 必填：起始章节", ge=1)
    description: Optional[str] = Field(default=None, description="revise 改纲说明")
    as_json: bool = Field(default=False, description="JSON 输出")

class QualityScoreInput(BaseModel):
    """启发式文本统计输入；不执行独立机器门禁或语义审稿。"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: score/trend", pattern="^(score|trend)$")
    chapter_file: Optional[str] = Field(default=None, description="score 必填：章节文件路径")
    chapter: Optional[int] = Field(default=None, description="score 必填：章节号", ge=1)
    book_dir: str = Field(..., description="书籍工程目录路径")
    from_chapter: int = Field(default=1, description="trend 起始章", ge=1)
    to_chapter: int = Field(default=999, description="trend 结束章", ge=1)
    markdown: bool = Field(default=False, description="输出 Markdown")
    threshold: Optional[float] = Field(default=None, description="score 阈值")

class BeatSheetInput(BaseModel):
    """Beat Sheet输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: generate/expand/validate",
                        pattern="^(generate|expand|validate)$")
    book_dir: str = Field(..., description="书籍工程目录路径")
    chapter: int = Field(..., description="章节号", ge=1)
    beat: Optional[int] = Field(default=None, description="expand 必填：Beat 编号", ge=1)
    manuscript: Optional[str] = Field(default=None, description="validate 正文路径")
    output: Optional[str] = Field(default=None, description="expand 输出路径")
    as_json: bool = Field(default=False, description="JSON 输出")

class ChapterSynthesizerInput(BaseModel):
    """章节合成输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(default="check", description="操作: synthesize/check/polish",
                        pattern="^(synthesize|check|polish)$")
    book_dir: str = Field(..., description="书籍工程目录路径")
    chapter: int = Field(..., description="章节号", ge=1)
    manuscript: Optional[str] = Field(default=None, description="可选正文文件路径")

class GateRepairInput(BaseModel):
    """门禁修复输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    book_dir: str = Field(..., description="书籍工程目录路径")
    chapter: int = Field(..., description="章节号", ge=1)
    gate_report: Optional[str] = Field(default=None, description="门禁报告路径")
    markdown: bool = Field(default=False, description="Markdown 格式")
    output: Optional[str] = Field(default=None, description="输出文件路径")

class EditorialManagerInput(BaseModel):
    """编辑团队管理输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: snapshot/status/need-human",
                        pattern="^(snapshot|status|need-human)$")
    book_dir: str = Field(..., description="书籍工程目录路径")
    chapter: Optional[int] = Field(default=None, description="snapshot 必填：章节号", ge=1)
    last: Optional[int] = Field(default=None, description="status 最近N条", ge=1)

class HooksInput(BaseModel):
    """Hook触发输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: session-start/guard-outline/check-prose/detect-gaps/pre-compact",
                        pattern="^(session-start|guard-outline|check-prose|detect-gaps|pre-compact)$")
    book_dir: Optional[str] = Field(default=None, description="书籍工程目录路径")
    chapter: Optional[int] = Field(default=None, description="guard-outline 必填：章节号", ge=1)
    file: Optional[str] = Field(default=None, description="check-prose 必填：文件路径")

class RAGRetrieverInput(BaseModel):
    """RAG检索输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: build/query/status", pattern="^(build|query|status)$")
    book_dir: str = Field(..., description="书籍工程目录路径")
    query: Optional[str] = Field(default=None, description="查询内容（query操作）")
    top: int = Field(default=4, description="返回结果数", ge=1, le=10)

class InitBookInput(BaseModel):
    """初始化书籍输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(..., description="书名")
    genre: str = Field(..., description="题材")
    platform: str = Field(..., description="平台")
    parent_dir: Optional[str] = Field(default=None, description="工程父目录（--dir）")
    force: bool = Field(default=False, description="覆盖重建缺失模板")

class ResumeInput(BaseModel):
    """会话恢复输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    book_dir: str = Field(..., description="书籍工程目录路径")
    as_json: bool = Field(default=False, description="JSON 输出")

class NormalizePunctInput(BaseModel):
    """标点归一化输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    file_path: str = Field(..., description="文件路径")
    check: bool = Field(default=False, description="仅检查不修改")
    strip_markdown: bool = Field(default=False, description="清理正文残留 Markdown 标记")

class ValidateTrackingInput(BaseModel):
    """追踪验证输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    book_dir: str = Field(..., description="书籍工程目录路径")

class ChapterTransactionInput(BaseModel):
    """章事务输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: prepare/validate/commit/recover/status",
                        pattern="^(prepare|validate|commit|recover|status)$")
    book_dir: str = Field(..., description="书籍工程目录路径")
    chapter: Optional[int] = Field(default=None, description="prepare 必填：章节号", ge=1)
    chapter_file: Optional[str] = Field(default=None, description="可选章节文件名")
    allow_unlocked_outline: bool = Field(default=False, description="仅作者明确授权时使用")
    min_chars: Optional[int] = Field(default=None, description="validate 必填：最小字数", ge=0)
    max_chars: Optional[int] = Field(default=None, description="validate 必填：最大字数", ge=0)
    declare: Optional[str] = Field(default=None, description="validate 必填：配额声明")
    self_review_confirmed: bool = Field(default=False, description="commit 确认已完成语义自查")

class TrackingDeltaInput(BaseModel):
    """追踪增量输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: check/apply-summary", pattern="^(check|apply-summary)$")
    delta_file: str = Field(..., description="tracking-delta.json 路径")
    chapter_file: Optional[str] = Field(default=None, description="check 必填：章节正文路径")
    ledger: Optional[str] = Field(default=None, description="check 可选：伏笔台账路径")
    summary_file: Optional[str] = Field(default=None, description="apply-summary 必填：章节摘要路径")

class TimelineManagerInput(BaseModel):
    """时间线管理输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: build/check/viz/anchor/status/archive",
                        pattern="^(build|check|viz|anchor|status|archive)$")
    book_dir: str = Field(..., description="书籍工程目录路径")
    chapter: Optional[int] = Field(default=None, description="章节号", ge=1)
    through_chapter: Optional[int] = Field(default=None, description="archive 截止章节号", ge=1)
    output: Optional[str] = Field(default=None, description="输出路径")
    as_json: bool = Field(default=False, description="JSON 输出")

class AuthorPreferencesInput(BaseModel):
    """作者偏好输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="操作: query/check/remember/replace/forget",
                        pattern="^(query|check|remember|replace|forget)$")
    workspace: str = Field(..., description="工作区路径")
    kind: Optional[str] = Field(default=None, description="偏好类型")
    scope: Optional[str] = Field(default=None, description="作用域（remember必填）")
    scope_value: Optional[str] = Field(default=None, description="作用域值（remember必填）")
    key: Optional[str] = Field(default=None, description="偏好键（remember必填）")
    text: Optional[str] = Field(default=None, description="偏好文本")
    entry_id: Optional[str] = Field(default=None, description="条目ID（check/replace/forget必填）")
    evidence: Optional[str] = Field(default=None, description="作者明确确认原话")
    expected_revision: Optional[int] = Field(default=None, description="预期版本号", ge=0)
    event_id: Optional[str] = Field(default=None, description="幂等事件ID")
    author_confirmed: bool = Field(default=False, description="作者已明确确认")

class SourceMaterializeInput(BaseModel):
    """原稿无损落盘输入"""
    model_config = ConfigDict(str_strip_whitespace=True)

    source: str = Field(..., description="源文件路径（或 --text-json 模式下的 JSON 字符串文件）")
    destination: str = Field(..., description="目标文件路径")
    text_json: bool = Field(default=False, description="以 UTF-8 JSON 单字符串形式落盘")
