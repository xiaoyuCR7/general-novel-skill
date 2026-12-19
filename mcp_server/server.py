#!/usr/bin/env python3
"""
general-novel-skill MCP Server
将小说创作技能封装为MCP Server，支持任何MCP客户端调用

使用方法:
    python server.py                    # stdio模式（默认，用于本地集成）
    python server.py --http --port 8000 # HTTP模式（用于远程服务）
"""

import sys
import json

if __package__:
    from .adapters import (
        SCRIPT_DIR,
        _FLOW_TIMEOUT,
        _run_script,
        _check_text_args,
        _style_fingerprint_args,
        _rhythm_guard_args,
        _deconstruct_args,
        _outline_anchor_args,
        _event_matrix_args,
        _entity_index_args,
        _story_graph_args,
        _research_args,
        _style_library_args,
        _content_expander_args,
        _novel_flow_args,
        _quality_score_args,
        _beat_sheet_args,
        _chapter_synthesizer_args,
        _gate_repair_args,
        _editorial_manager_args,
        _hooks_args,
        _rag_retriever_args,
        _init_book_args,
        _chapter_transaction_args,
        _tracking_delta_args,
        _timeline_manager_args,
        _author_preferences_args,
        _source_materialize_args,
    )
    from .models import (
        ResponseFormat,
        CheckTextInput,
        StyleFingerprintInput,
        RhythmGuardInput,
        DeconstructInput,
        OutlineAnchorInput,
        EventMatrixInput,
        EntityIndexInput,
        StoryGraphInput,
        ResearchInput,
        StyleLibraryInput,
        ContentExpanderInput,
        ContextManagerInput,
        NovelFlowInput,
        QualityScoreInput,
        BeatSheetInput,
        ChapterSynthesizerInput,
        GateRepairInput,
        EditorialManagerInput,
        HooksInput,
        RAGRetrieverInput,
        InitBookInput,
        ResumeInput,
        NormalizePunctInput,
        ValidateTrackingInput,
        ChapterTransactionInput,
        TrackingDeltaInput,
        TimelineManagerInput,
        AuthorPreferencesInput,
        SourceMaterializeInput,
    )
else:
    from adapters import (
        SCRIPT_DIR,
        _FLOW_TIMEOUT,
        _run_script,
        _check_text_args,
        _style_fingerprint_args,
        _rhythm_guard_args,
        _deconstruct_args,
        _outline_anchor_args,
        _event_matrix_args,
        _entity_index_args,
        _story_graph_args,
        _research_args,
        _style_library_args,
        _content_expander_args,
        _novel_flow_args,
        _quality_score_args,
        _beat_sheet_args,
        _chapter_synthesizer_args,
        _gate_repair_args,
        _editorial_manager_args,
        _hooks_args,
        _rag_retriever_args,
        _init_book_args,
        _chapter_transaction_args,
        _tracking_delta_args,
        _timeline_manager_args,
        _author_preferences_args,
        _source_materialize_args,
    )
    from models import (
        ResponseFormat,
        CheckTextInput,
        StyleFingerprintInput,
        RhythmGuardInput,
        DeconstructInput,
        OutlineAnchorInput,
        EventMatrixInput,
        EntityIndexInput,
        StoryGraphInput,
        ResearchInput,
        StyleLibraryInput,
        ContentExpanderInput,
        ContextManagerInput,
        NovelFlowInput,
        QualityScoreInput,
        BeatSheetInput,
        ChapterSynthesizerInput,
        GateRepairInput,
        EditorialManagerInput,
        HooksInput,
        RAGRetrieverInput,
        InitBookInput,
        ResumeInput,
        NormalizePunctInput,
        ValidateTrackingInput,
        ChapterTransactionInput,
        TrackingDeltaInput,
        TimelineManagerInput,
        AuthorPreferencesInput,
        SourceMaterializeInput,
    )


# 保留在 server.py 顶层以兼容 test_context_manager.py 的 AST 独立提取检查
def _context_manager_args(params):
    """Adapt the public compact alias to the actual read-only compress CLI."""
    if params.action == "select":
        return ["select", params.book_dir, "--chapter", str(params.chapter), "--json"]
    if params.action == "compact":
        return ["compress", params.book_dir, "--from", "1", "--to", str(params.chapter)]
    raise ValueError("unsupported context action")


# 尝试导入mcp
HAS_MCP = False
try:
    from mcp.server.fastmcp import FastMCP
    HAS_MCP = True
except ImportError:
    pass


# ============ MCP Server 定义 ============

def create_mcp_server():
    """创建并配置MCP Server"""
    if not HAS_MCP:
        raise ImportError("MCP SDK未安装，请运行: pip install mcp")

    mcp = FastMCP("general_novel_skill_mcp")

    @mcp.tool(
        name="novel_check_text",
        annotations={
            "title": "文本质量检查",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def novel_check_text(params: CheckTextInput) -> str:
        """执行7 Gate质量检查，检测AI腔、毒句式、禁用词、伏笔超期等问题。"""
        try:
            args = _check_text_args(
                params.file_path, params.min_chars, params.max_chars,
                params.ledger, params.current_chapter, params.gate_report,
                params.deslop, params.plain_text,
                params.max_avg_para, params.check_abstract_words,
            )
            return json.dumps(_run_script("check_text", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_style_fingerprint",
        annotations={
            "title": "文风指纹提取与比对",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def novel_style_fingerprint(params: StyleFingerprintInput) -> str:
        """提取或比对书籍的六维文风指纹。"""
        try:
            args = _style_fingerprint_args(
                params.action, params.files, params.current, params.anchor,
                params.output, params.title, params.tolerance,
            )
            return json.dumps(_run_script("style_fingerprint", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_rhythm_guard",
        annotations={
            "title": "节奏守卫检查",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_rhythm_guard(params: RhythmGuardInput) -> str:
        """检查章节节奏配额、事件冷却与档位分布。"""
        try:
            args = _rhythm_guard_args(
                params.quota_file, params.chapter_file, params.chapter,
                params.declare, params.plan_dir, params.gate_state,
            )
            return json.dumps(_run_script("rhythm_guard", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_deconstruct",
        annotations={
            "title": "拆文分析",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def novel_deconstruct(params: DeconstructInput) -> str:
        """拆解对标书，提取四维统计、结构、节奏或文风指纹。"""
        try:
            args = _deconstruct_args(
                params.action, params.files, params.file_path,
                params.output_dir, params.title, params.tolerance,
            )
            return json.dumps(_run_script("deconstruct", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_outline_anchor",
        annotations={
            "title": "大纲锚点管理",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_outline_anchor(params: OutlineAnchorInput) -> str:
        """管理大纲锚点配额，包括初始化、推进、注入约束和检查。"""
        try:
            args = _outline_anchor_args(
                params.action, params.book_dir, params.chapter, params.quota,
                params.total, params.volumes, params.output,
                params.last_c_chapter, params.volume_end, params.as_json,
            )
            return json.dumps(_run_script("outline_anchor", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_event_matrix",
        annotations={
            "title": "事件矩阵管理",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_event_matrix(params: EventMatrixInput) -> str:
        """管理5+1类事件，包括推荐、记录和查询冷却状态。"""
        try:
            args = _event_matrix_args(
                params.action, params.book_dir, params.event_type, params.chapter, params.gear,
            )
            return json.dumps(_run_script("event_matrix", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_entity_index",
        annotations={
            "title": "实体索引管理",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_entity_index(params: EntityIndexInput) -> str:
        """构建实体索引或执行语义检索。"""
        try:
            args = _entity_index_args(params.action, params.book_dir, params.query)
            return json.dumps(_run_script("entity_index", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_story_graph",
        annotations={
            "title": "知识图谱管理",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_story_graph(params: StoryGraphInput) -> str:
        """管理故事知识图谱，包括构建、查询、级联标记和影响分析。"""
        try:
            args = _story_graph_args(
                params.action, params.book_dir, params.node, params.chapter,
                params.from_chapter, params.description, params.output,
                params.depth, params.from_scratch,
            )
            return json.dumps(_run_script("story_graph", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_research",
        annotations={
            "title": "联网调研",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": True,
        },
    )
    async def novel_research(params: ResearchInput) -> str:
        """执行联网调研规划、缺口识别、关键词生成与资料归档。"""
        try:
            args = _research_args(
                params.action, params.book_dir, params.genre, params.topic,
                params.dimension, params.source, params.source_file,
                params.url, params.depth, params.as_json,
            )
            return json.dumps(_run_script("research_agent", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_style_library",
        annotations={
            "title": "风格库管理",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_style_library(params: StyleLibraryInput) -> str:
        """跨书风格库管理，包括导入、搜索、应用和删除风格。"""
        try:
            args = _style_library_args(
                params.action, params.book_dir, params.name, params.genre,
                params.tags, params.notes, params.tag, params.keyword,
                None, params.style_id, params.target, params.force,
            )
            return json.dumps(_run_script("style_library", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_content_expander",
        annotations={
            "title": "智能内容扩充",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def novel_content_expander(params: ContentExpanderInput) -> str:
        """智能内容扩充分析，提供五维扩充建议。"""
        try:
            args = _content_expander_args(
                params.action, params.file_path, params.target,
                params.expand_type, params.strategy, params.num,
                params.as_json, params.output,
            )
            return json.dumps(_run_script("content_expander", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_context_manager",
        annotations={
            "title": "上下文管理",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def novel_context_manager(params: ContextManagerInput) -> str:
        """最小上下文选取和压缩，解决百万字上下文爆炸问题。"""
        try:
            args = _context_manager_args(params)
            return json.dumps(_run_script("context_manager", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_flow",
        annotations={
            "title": "小说流程编排",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_flow(params: NovelFlowInput) -> str:
        """统一流程执行，包括状态检查、准备、写作、日更、修订和报告。"""
        try:
            args = _novel_flow_args(
                params.action, params.book_dir, params.chapter, params.chapters,
                params.quota, params.from_chapter, params.description, params.as_json,
            )
            return json.dumps(_run_script("novel_flow", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_quality_score",
        annotations={
            "title": "文本统计观察",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def novel_quality_score(params: QualityScoreInput) -> str:
        """七维启发式文本统计；分数和等级不代表文学质量。"""
        try:
            args = _quality_score_args(
                params.action, params.book_dir, params.chapter_file, params.chapter,
                params.from_chapter, params.to_chapter, params.markdown, params.threshold,
            )
            return json.dumps(_run_script("quality_score", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_beat_sheet",
        annotations={
            "title": "Beat Sheet生成",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_beat_sheet(params: BeatSheetInput) -> str:
        """Beat Sheet多步流水线，包括分镜生成、扩写和合成校验。"""
        try:
            args = _beat_sheet_args(
                params.action, params.book_dir, params.chapter, params.beat,
                params.manuscript, params.output, params.as_json,
            )
            return json.dumps(_run_script("beat_sheet_generator", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_chapter_synthesizer",
        annotations={
            "title": "章节合成",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_chapter_synthesizer(params: ChapterSynthesizerInput) -> str:
        """章节合成器，Beat拼接+过渡检测+质量校验+润色提示。"""
        try:
            args = _chapter_synthesizer_args(
                params.action, params.book_dir, params.chapter, params.manuscript,
            )
            return json.dumps(_run_script("chapter_synthesizer", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_gate_repair",
        annotations={
            "title": "门禁修复",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def novel_gate_repair(params: GateRepairInput) -> str:
        """门禁修复计划，分析失败原因并生成最短修复路径。"""
        try:
            args = _gate_repair_args(
                params.book_dir, params.chapter, params.gate_report,
                params.markdown, params.output,
            )
            return json.dumps(_run_script("gate_repair", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_editorial_manager",
        annotations={
            "title": "编辑团队管理",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_editorial_manager(params: EditorialManagerInput) -> str:
        """编辑团队状态管理，包括快照、状态查询和人工介入检测。"""
        try:
            args = _editorial_manager_args(
                params.action, params.book_dir, params.chapter, params.last,
            )
            return json.dumps(_run_script("editorial_manager", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_hooks",
        annotations={
            "title": "自动化Hook",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_hooks(params: HooksInput) -> str:
        """自动化Hook机制，包括会话开始、大纲守卫、正文扫描、缺口检测、压缩前快照。"""
        try:
            args = _hooks_args(params.action, params.book_dir, params.chapter, params.file)
            return json.dumps(_run_script("hooks", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_rag_retriever",
        annotations={
            "title": "RAG检索增强",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_rag_retriever(params: RAGRetrieverInput) -> str:
        """BM25两级语义检索，包括增量索引、查询缓存和命中可解释。"""
        try:
            args = _rag_retriever_args(params.action, params.book_dir, params.query, params.top)
            return json.dumps(_run_script("rag_retriever", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_init_book",
        annotations={
            "title": "初始化书籍工程",
            "readOnlyHint": False,
            "destructiveHint": True,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_init_book(params: InitBookInput) -> str:
        """一键初始化书籍工程，创建目录骨架和追踪文件。"""
        try:
            args = _init_book_args(
                params.title, params.genre, params.platform, params.parent_dir, params.force,
            )
            return json.dumps(_run_script("init_book", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_resume",
        annotations={
            "title": "会话恢复",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def novel_resume(params: ResumeInput) -> str:
        """恢复写作会话，检查欠账和追踪文件状态。"""
        try:
            args = [params.book_dir] + (["--json"] if params.as_json else [])
            return json.dumps(_run_script("resume", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_normalize_punct",
        annotations={
            "title": "标点归一化",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_normalize_punct(params: NormalizePunctInput) -> str:
        """标点符号归一化与 Markdown 残留检查。"""
        try:
            args = [params.file_path]
            if params.check:
                args.append("--check")
            if params.strip_markdown:
                args.append("--strip-markdown")
            return json.dumps(_run_script("normalize_punct", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_validate_tracking",
        annotations={
            "title": "追踪文件验证",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    )
    async def novel_validate_tracking(params: ValidateTrackingInput) -> str:
        """验证追踪文件格式，防止模型写歪。"""
        try:
            return json.dumps(_run_script("validate_tracking", [params.book_dir]), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_chapter_transaction",
        annotations={
            "title": "章事务管理",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_chapter_transaction(params: ChapterTransactionInput) -> str:
        """管理单章日志事务：prepare、validate、commit、recover 与 status。"""
        try:
            args = _chapter_transaction_args(
                params.action, params.book_dir, params.chapter, params.chapter_file,
                params.allow_unlocked_outline, params.min_chars, params.max_chars,
                params.declare, params.self_review_confirmed,
            )
            return json.dumps(_run_script("chapter_transaction", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_tracking_delta",
        annotations={
            "title": "追踪增量核对",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_tracking_delta(params: TrackingDeltaInput) -> str:
        """核对追踪变更的正文逐字出处（check）或生成摘要条目（apply-summary）。"""
        try:
            args = _tracking_delta_args(
                params.action, params.delta_file, params.chapter_file,
                params.ledger, params.summary_file,
            )
            return json.dumps(_run_script("tracking_delta", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_timeline_manager",
        annotations={
            "title": "时间线管理",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_timeline_manager(params: TimelineManagerInput) -> str:
        """管理时间线构建、校验、锚点检查与卷级归档。"""
        try:
            args = _timeline_manager_args(
                params.action, params.book_dir, params.chapter,
                params.through_chapter, params.output, params.as_json,
            )
            return json.dumps(_run_script("timeline_manager", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_author_preferences",
        annotations={
            "title": "作者偏好管理",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_author_preferences(params: AuthorPreferencesInput) -> str:
        """查询或显式更新工作区作者偏好（带乐观锁与确认门禁）。"""
        try:
            args = _author_preferences_args(
                params.action, params.workspace, params.kind, params.scope,
                params.scope_value, params.key, params.text, params.entry_id,
                params.evidence, params.expected_revision, params.event_id,
                params.author_confirmed,
            )
            return json.dumps(_run_script("author_preferences", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    @mcp.tool(
        name="novel_source_materialize",
        annotations={
            "title": "原稿无损落盘",
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    )
    async def novel_source_materialize(params: SourceMaterializeInput) -> str:
        """原稿字节无损复制或会话文本 UTF-8 落盘，拒绝覆盖已有不同文件。"""
        try:
            args = _source_materialize_args(params.source, params.destination, params.text_json)
            return json.dumps(_run_script("source_materialize", args), indent=2)
        except Exception as e:
            return json.dumps({"success": False, "error": str(e)}, indent=2)

    return mcp


def main():
    """主入口"""
    if not HAS_MCP:
        print("错误: MCP SDK未安装", file=sys.stderr)
        print("请安装: pip install mcp", file=sys.stderr)
        print("\n或使用 stdio 模式运行:", file=sys.stderr)
        print("  python server.py", file=sys.stderr)
        sys.exit(1)

    import argparse
    parser = argparse.ArgumentParser(description="general-novel-skill MCP Server")
    parser.add_argument("--http", action="store_true", help="使用HTTP模式（默认stdio）")
    parser.add_argument("--port", type=int, default=8000, help="HTTP端口（默认8000）")
    args = parser.parse_args()

    mcp = create_mcp_server()

    if args.http:
        print(f"启动HTTP服务器，端口 {args.port}...", file=sys.stderr)
        mcp.settings.port = args.port
        mcp.run(transport="streamable-http")
    else:
        print("启动stdio服务器...", file=sys.stderr)
        mcp.run()


if __name__ == "__main__":
    main()
