"""
general-novel-skill MCP Server — 脚本执行器与纯函数参数适配器
供 MCP Tool 与单元测试共享；不依赖 mcp / pydantic。
"""

import sys
import subprocess
from pathlib import Path

# 添加scripts目录到路径
SCRIPT_DIR = Path(__file__).parent.parent / "scripts"
if str(SCRIPT_DIR) not in sys.path:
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
