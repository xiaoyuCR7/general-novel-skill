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
import subprocess
from pathlib import Path
from typing import Optional, List
from enum import Enum
from pydantic import BaseModel, Field, ConfigDict

# 添加scripts目录到路径
SCRIPT_DIR = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

try:
    import config
    _FLOW_TIMEOUT = getattr(config, "FLOW_SCRIPT_TIMEOUT", 120)
except ImportError:
    _FLOW_TIMEOUT = 120


def _run_script(name, args, book_dir=None):
    """以子进程方式运行 scripts/<name>.py，捕获 UTF-8 输出。"""
    script = SCRIPT_DIR / f"{name}.py"
    if not script.exists():
        return {"success": False, "error": f"脚本不存在: {name}"}
    try:
        r = subprocess.run(
            [sys.executable, str(script), *args],
            capture_output=True, text=True,
            encoding="utf-8", errors="replace",
            cwd=str(book_dir) if book_dir else None,
            timeout=_FLOW_TIMEOUT,
        )
        return {
            "success": r.returncode == 0,
            "exit_code": r.returncode,
            "stdout": r.stdout,
            "stderr": r.stderr,
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"脚本执行超时: {name}"}
    except Exception as e:
        return {"success": False, "error": f"脚本执行异常: {e}"}


# ============ 纯函数参数适配器（供 MCP Tool 与单元测试共享） ============

def _check_text_args(file_path, min_chars=2000, max_chars=3500, ledger=None,
                     current_chapter=None, gate_report=False, deslop=False, plain_text=False,
                     max_avg_para=None, check_abstract_words=False):
    args = [file_path, "--min-chars", str(min_chars), "--max-chars", str(max_chars)]
    if ledger:
        args.extend(["--ledger", ledger])
    if current_chapter is not None:
        args.extend(["--current-chapter", str(current_chapter)])
    if gate_report or max_avg_para is not None:
        args.append("--gate-report")
    if deslop:
        args.append("--deslop")
    if plain_text:
        args.append("--plain-text")
    if max_avg_para is not None:
        args.extend(["--max-avg-para", str(max_avg_para)])
    if check_abstract_words:
        args.append("--check-abstract-words")
    return args


def _style_fingerprint_args(action, files=None, current=None, anchor=None,
                            output=None, title=None, tolerance=None):
    if action == "extract":
        if not files:
            raise ValueError("extract requires files")
        args = ["extract"]
        if output:
            args.extend(["--output", output])
        if title:
            args.extend(["--title", title])
        if tolerance is not None:
            args.extend(["--tolerance", str(tolerance)])
        args.extend(files)
        return args
    if action == "compare":
        if not current or not anchor:
            raise ValueError("compare requires current and anchor")
        args = ["compare"]
        if tolerance is not None:
            args.extend(["--tolerance", str(tolerance)])
        args.extend([current, anchor])
        return args
    raise ValueError("unsupported style_fingerprint action")


def _rhythm_guard_args(quota_file, chapter_file=None, chapter=None, declare=None,
                       plan_dir=None, gate_state=False, recommend=None, record=None):
    if not quota_file:
        raise ValueError("rhythm_guard requires quota_file")
    args = ["--quota", quota_file]
    if chapter_file:
        args.extend(["--chapter-file", chapter_file])
    if chapter is not None:
        args.extend(["--chapter", str(chapter)])
    if declare:
        args.append(f"--declare={declare}")
    if plan_dir:
        args.extend(["--plan-dir", plan_dir])
    if gate_state:
        args.append("--gate-state")
    if recommend is not None:
        args.extend(["--recommend", str(recommend)])
    if record:
        args.extend(["--record", record])
    return args


def _deconstruct_args(action, files=None, file_path=None, output_dir=None,
                      title=None, tolerance=None):
    target_files = list(files or [])
    if file_path and file_path not in target_files:
        target_files.insert(0, file_path)
    if not target_files:
        raise ValueError("deconstruct requires at least one file")
    args = [action]
    if output_dir:
        args.extend(["--output", output_dir])
    if action == "fingerprint":
        if title:
            args.extend(["--title", title])
        if tolerance is not None:
            args.extend(["--tolerance", str(tolerance)])
    args.extend(target_files)
    return args


def _outline_anchor_args(action, book_dir, chapter=None, quota=None,
                         total=None, volumes=None, output=None,
                         last_c_chapter=None, volume_end=False, as_json=False):
    args = [action]
    if action == "init":
        if total is None or volumes is None:
            raise ValueError("init requires total and volumes")
        args.extend(["--total", str(total), "--volumes", str(volumes)])
    elif action == "inject":
        if chapter is None:
            raise ValueError("inject requires chapter")
        args.extend(["--chapter", str(chapter)])
        if output:
            args.extend(["--output", output])
    elif action == "check":
        if chapter is None:
            raise ValueError("check requires chapter")
        args.extend(["--chapter", str(chapter)])
        if quota:
            args.extend(["--quota", quota])
        if last_c_chapter is not None:
            args.extend(["--last-c-chapter", str(last_c_chapter)])
    elif action == "advance":
        if chapter is None:
            raise ValueError("advance requires chapter")
        args.extend(["--chapter", str(chapter)])
        if volume_end:
            args.append("--volume-end")
    elif action == "status":
        if as_json:
            args.append("--json")
    else:
        raise ValueError("unsupported outline_anchor action")
    args.append(book_dir)
    return args


def _event_matrix_args(action, book_dir, event_type=None, chapter=None, gear=None):
    if action not in {"recommend", "record", "status"}:
        raise ValueError("unsupported event_matrix action")
    args = []
    if gear:
        args.extend(["--gear", gear])
    if event_type:
        args.extend(["--event", event_type])
    if chapter is not None:
        args.extend(["--chapter", str(chapter)])
    args.extend([action, book_dir])
    return args


def _entity_index_args(action, book_dir, query=None):
    args = [action, book_dir]
    if query:
        args.append(query)
    return args


def _story_graph_args(action, book_dir, node=None, chapter=None, from_chapter=None,
                      description=None, output=None, depth=1, from_scratch=False):
    args = [action, book_dir]
    if action in {"query", "impact"}:
        if not node and not (action == "impact" and chapter is not None):
            raise ValueError(f"{action} requires node")
        if node:
            args.append(node)
        if action == "impact" and chapter is not None:
            args.extend(["--chapter", str(chapter)])
    if action == "query" and depth != 1:
        args.extend(["--depth", str(depth)])
    if action == "cascade":
        if from_chapter is None:
            raise ValueError("cascade requires from_chapter")
        args.extend(["--from-chapter", str(from_chapter)])
        if description:
            args.extend(["--desc", description])
    if action == "update":
        if chapter is None:
            raise ValueError("update requires chapter")
        args.extend(["--chapter", str(chapter)])
    if action == "export" and output:
        args.extend(["--output", output])
    if action == "build" and from_scratch:
        args.append("--from-scratch")
    return args


def _research_args(action, book_dir=None, genre=None, topic=None, dimension=None,
                   source=None, source_file=None, url=None, depth=None, as_json=False):
    args = [action]
    if action == "keywords":
        if genre:
            args.extend(["--genre", genre])
        if topic:
            args.extend(["--topic", topic])
        if as_json:
            args.append("--json")
        return args
    if not book_dir:
        raise ValueError(f"{action} requires book_dir")
    if action == "gaps":
        if as_json:
            args.append("--json")
        args.append(book_dir)
        return args
    if action == "store":
        if not dimension:
            raise ValueError("store requires dimension")
        args.extend(["--dimension", dimension])
        if source:
            args.extend(["--source", source])
        if source_file:
            args.extend(["--source-file", source_file])
        if url:
            args.extend(["--url", url])
        args.append(book_dir)
        return args
    if action == "plan":
        if depth is not None:
            args.extend(["--depth", str(depth)])
        if as_json:
            args.append("--json")
        args.append(book_dir)
        return args
    raise ValueError("unsupported research action")


def _style_library_args(action, book_dir=None, name=None, genre=None, tags=None,
                        notes=None, tag=None, keyword=None, limit=None,
                        style_id=None, target=None, force=False, fmt=None):
    args = [action]
    if action == "import":
        if not book_dir:
            raise ValueError("import requires book_dir")
        if name:
            args.extend(["--name", name])
        if genre:
            args.extend(["--genre", genre])
        if tags:
            args.extend(["--tags", tags])
        if notes:
            args.extend(["--notes", notes])
        args.append(book_dir)
        return args
    if action == "list":
        if fmt:
            args.extend(["--format", fmt])
        return args
    if action == "search":
        if genre:
            args.extend(["--genre", genre])
        if tag:
            args.extend(["--tag", tag])
        if keyword:
            args.extend(["--keyword", keyword])
        if limit is not None:
            args.extend(["--limit", str(limit)])
        if fmt:
            args.extend(["--format", fmt])
        return args
    if action == "apply":
        if not style_id or not target:
            raise ValueError("apply requires style_id and target")
        args.extend(["--target", target, style_id])
        return args
    if action == "delete":
        if not style_id:
            raise ValueError("delete requires style_id")
        if force:
            args.append("--force")
        args.append(style_id)
        return args
    raise ValueError("unsupported style_library action")


def _content_expander_args(action, file_path, target=None, expand_type=None,
                           strategy=None, num=None, as_json=False, output=None):
    args = [action]
    if action in {"analyze", "priority", "expand"}:
        if target is not None:
            args.extend(["--target", str(target)])
        if expand_type:
            args.extend(["--type", expand_type])
        if as_json:
            args.append("--json")
        if output and action in {"analyze", "expand"}:
            args.extend(["--output", output])
        args.append(file_path)
        return args
    if action == "suggest":
        if not strategy:
            raise ValueError("suggest requires strategy")
        args.extend(["--strategy", strategy])
        if target is not None:
            args.extend(["--target", str(target)])
        if num is not None:
            args.extend(["--num", str(num)])
        args.append(file_path)
        return args
    raise ValueError("unsupported content_expander action")


def _context_manager_args(params):
    """Adapt the public compact alias to the actual read-only compress CLI."""
    if params.action == "select":
        return ["select", params.book_dir, "--chapter", str(params.chapter), "--json"]
    if params.action == "compact":
        return ["compress", params.book_dir, "--from", "1", "--to", str(params.chapter)]
    raise ValueError("unsupported context action")


def _novel_flow_args(action, book_dir, chapter=None, chapters=None, quota=None,
                     from_chapter=None, description=None, as_json=False):
    args = [action]
    if action in {"prepare", "write"}:
        if chapter is None:
            raise ValueError(f"{action} requires chapter")
        args.extend(["--chapter", str(chapter)])
        if quota:
            args.extend(["--quota", quota])
    elif action == "daily":
        if chapters is not None:
            args.extend(["--chapters", str(chapters)])
    elif action == "revise":
        if from_chapter is None:
            raise ValueError("revise requires from_chapter")
        args.extend(["--from-chapter", str(from_chapter)])
        if description:
            args.extend(["--description", description])
    elif action not in {"status", "report", "unlock", "snapshots"}:
        raise ValueError("unsupported novel_flow action")
    if as_json and action in {"status", "prepare", "write", "daily", "revise"}:
        args.append("--json")
    args.append(book_dir)
    return args


def _quality_score_args(action, book_dir, chapter_file=None, chapter=None,
                        from_chapter=1, to_chapter=999, markdown=False, threshold=None):
    if action == "trend":
        args = ["trend", "--book-dir", book_dir,
                "--from", str(from_chapter), "--to", str(to_chapter)]
        if markdown:
            args.append("--markdown")
        return args
    if action == "score":
        if not chapter_file or chapter is None:
            raise ValueError("score requires chapter_file and chapter")
        args = ["score", chapter_file, "--chapter", str(chapter), "--book-dir", book_dir]
        if markdown:
            args.append("--markdown")
        if threshold is not None:
            args.extend(["--threshold", str(threshold)])
        return args
    raise ValueError("unsupported quality action")


def _beat_sheet_args(action, book_dir, chapter, beat=None, manuscript=None,
                     output=None, as_json=False):
    args = [action, "--chapter", str(chapter)]
    if action == "expand":
        if beat is None:
            raise ValueError("expand requires beat")
        args.extend(["--beat", str(beat)])
        if output:
            args.extend(["--output", output])
    elif action == "validate":
        if manuscript:
            args.extend(["--manuscript", manuscript])
        if as_json:
            args.append("--json")
    elif action == "generate":
        if as_json:
            args.append("--json")
    else:
        raise ValueError("unsupported beat_sheet action")
    args.append(book_dir)
    return args


def _chapter_synthesizer_args(action, book_dir, chapter, manuscript=None):
    if action not in {"synthesize", "check", "polish"}:
        raise ValueError("unsupported chapter_synthesizer action")
    args = ["--chapter", str(chapter)]
    if manuscript:
        args.extend(["--manuscript", manuscript])
    args.extend([action, book_dir])
    return args


def _gate_repair_args(book_dir, chapter, gate_report=None, markdown=False, output=None):
    args = ["--chapter", str(chapter)]
    if gate_report:
        args.extend(["--gate-report", gate_report])
    if markdown:
        args.append("--markdown")
    if output:
        args.extend(["--output", output])
    args.append(book_dir)
    return args


def _editorial_manager_args(action, book_dir, chapter=None, last=None):
    if action not in {"snapshot", "status", "need-human"}:
        raise ValueError("unsupported editorial_manager action")
    args = [action]
    if action == "snapshot":
        if chapter is None:
            raise ValueError("snapshot requires chapter")
        args.extend(["--chapter", str(chapter)])
    elif action == "status" and last is not None:
        args.extend(["--last", str(last)])
    args.append(book_dir)
    return args


def _hooks_args(action, book_dir=None, chapter=None, file=None):
    if action == "check-prose":
        if not file:
            raise ValueError("check-prose requires file")
        args = ["check-prose"]
        if book_dir:
            args.extend(["--book-dir", book_dir])
        args.append(file)
        return args
    if not book_dir:
        raise ValueError(f"{action} requires book_dir")
    if action == "guard-outline":
        if chapter is None:
            raise ValueError("guard-outline requires chapter")
        return ["guard-outline", "--chapter", str(chapter), book_dir]
    if action in {"session-start", "detect-gaps", "pre-compact"}:
        return [action, book_dir]
    raise ValueError("unsupported hooks action")


def _rag_retriever_args(action, book_dir, query=None, top=4):
    args = [action, book_dir]
    if query:
        args.append(query)
    return args + ["--top", str(top)]


def _init_book_args(title, genre, platform, parent_dir=None, force=False):
    args = [title, "--genre", genre, "--platform", platform]
    if parent_dir:
        args.extend(["--dir", parent_dir])
    if force:
        args.append("--force")
    return args


def _chapter_transaction_args(action, book_dir, chapter=None, chapter_file=None,
                              allow_unlocked_outline=False, min_chars=None,
                              max_chars=None, declare=None, self_review_confirmed=False):
    if action == "prepare":
        if chapter is None:
            raise ValueError("prepare requires chapter")
        args = ["prepare", "--chapter", str(chapter)]
        if chapter_file:
            args.extend(["--chapter-file", chapter_file])
        if allow_unlocked_outline:
            args.append("--allow-unlocked-outline")
        args.append(book_dir)
        return args
    if action == "validate":
        if min_chars is None or max_chars is None or not declare:
            raise ValueError("validate requires min_chars, max_chars and declare")
        return ["validate", "--min-chars", str(min_chars), "--max-chars", str(max_chars),
                f"--declare={declare}", book_dir]
    if action == "commit":
        args = ["commit"]
        if self_review_confirmed:
            args.append("--self-review-confirmed")
        args.append(book_dir)
        return args
    if action in {"recover", "status"}:
        return [action, book_dir]
    raise ValueError("unsupported chapter_transaction action")


def _tracking_delta_args(action, delta_file, chapter_file=None, ledger=None, summary_file=None):
    if action == "check":
        if not chapter_file:
            raise ValueError("check requires chapter_file")
        args = ["check", "--chapter-file", chapter_file]
        if ledger:
            args.extend(["--ledger", ledger])
        args.append(delta_file)
        return args
    if action == "apply-summary":
        if not summary_file:
            raise ValueError("apply-summary requires summary_file")
        return ["apply-summary", "--summary-file", summary_file, delta_file]
    raise ValueError("unsupported tracking_delta action")


def _timeline_manager_args(action, book_dir, chapter=None, through_chapter=None,
                           output=None, as_json=False):
    if action not in {"build", "check", "viz", "anchor", "status", "archive"}:
        raise ValueError("unsupported timeline_manager action")
    args = []
    if chapter is not None:
        args.extend(["--chapter", str(chapter)])
    if through_chapter is not None:
        args.extend(["--through-chapter", str(through_chapter)])
    if output:
        args.extend(["--output", output])
    if as_json:
        args.append("--json")
    args.extend([action, book_dir])
    return args


def _author_preferences_args(action, workspace, kind=None, scope=None, scope_value=None,
                             key=None, text=None, entry_id=None, evidence=None,
                             expected_revision=None, event_id=None, author_confirmed=False):
    args = [action, "--workspace", workspace]
    if action == "query":
        if kind:
            args.extend(["--kind", kind])
        return args
    if action in {"check", "remember", "replace", "forget"}:
        if not evidence or expected_revision is None or not text:
            raise ValueError(f"{action} requires evidence, expected_revision and text")
        if author_confirmed:
            args.append("--author-confirmed")
        args.extend(["--evidence", evidence, "--expected-revision", str(expected_revision)])
        if event_id:
            args.extend(["--event-id", event_id])
        if action == "remember":
            if not scope or not scope_value or not kind or not key:
                raise ValueError("remember requires scope, scope_value, kind and key")
            args.extend(["--scope", scope, "--scope-value", scope_value,
                         "--kind", kind, "--key", key, "--text", text])
        else:
            if not entry_id:
                raise ValueError(f"{action} requires entry_id")
            args.extend(["--id", entry_id, "--text", text])
        return args
    raise ValueError("unsupported author_preferences action")


def _source_materialize_args(source, destination, text_json=False):
    args = []
    if text_json:
        args.append("--text-json")
    args.extend([source, destination])
    return args


# 尝试导入mcp
HAS_MCP = False
try:
    from mcp.server.fastmcp import FastMCP
    HAS_MCP = True
except ImportError:
    pass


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
