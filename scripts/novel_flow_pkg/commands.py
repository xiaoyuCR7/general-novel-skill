# -*- coding: utf-8 -*-
"""commands.py — 核心流程命令实现（status/prepare/check/track/report/daily/write）。"""

import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from .constants import DEFAULT_MAX_CHARS, DEFAULT_MIN_CHARS, _resolve_facade
from .helpers import (
    _find_chapter_file,
    check_foreshadow_overdue,
    check_gate_passed,
    check_tracking_sync,
    find_latest_chapter,
    find_next_chapter_outline,
    read_file_safe,
    run_script,
)
from .lock import acquire_lock, release_lock
from .snapshot import create_snapshot


def cmd_status(book_dir: Path, args) -> Dict[str, Any]:
    """status 命令 — 诊断书籍工程状态"""
    result = {
        "book_dir": str(book_dir),
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "checks": {},
        "recommendations": [],
    }

    # 1. 最新章节
    latest_ch = find_latest_chapter(book_dir)
    result["latest_chapter"] = latest_ch
    result["checks"]["has_chapters"] = latest_ch > 0

    # 2. 下一章章纲
    next_ch = find_next_chapter_outline(book_dir, latest_ch)
    result["next_chapter_with_outline"] = next_ch
    result["checks"]["next_outline_ready"] = next_ch is not None

    # 3. 门禁状态
    if latest_ch > 0:
        gate_passed = check_gate_passed(book_dir, latest_ch)
        result["checks"]["latest_gate_passed"] = gate_passed
        if not gate_passed:
            result["recommendations"].append(
                f"⚠️ 第{latest_ch}章门禁未通过，需执行修复后再写下一章"
            )
    else:
        result["checks"]["latest_gate_passed"] = True

    # 4. 追踪同步
    if latest_ch > 0:
        tracking = check_tracking_sync(book_dir, latest_ch)
        result["checks"]["tracking_sync"] = tracking
        unsynced = [k for k, v in tracking.items() if not v]
        if unsynced:
            result["recommendations"].append(
                f"⚠️ 追踪文件未同步到第{latest_ch}章：{', '.join(unsynced)}"
            )

    # 5. 超期伏笔
    overdue = check_foreshadow_overdue(book_dir, latest_ch)
    result["checks"]["overdue_foreshadows"] = len(overdue)
    if overdue:
        result["recommendations"].append(
            f"⚠️ 发现 {len(overdue)} 条超期伏笔（🔴），需处理后再继续"
        )

    # 6. 运行 resume.py（如果存在）
    rc, stdout, stderr = _resolve_facade("run_script", run_script)("resume.py", [str(book_dir)], book_dir)
    if rc == 0 and stdout:
        result["resume_output"] = stdout[:500]

    # 7. 大纲锚点状态
    rc, stdout, stderr = _resolve_facade("run_script", run_script)("outline_anchor.py", ["status", str(book_dir)], book_dir)
    if rc == 0 and stdout:
        result["anchor_status"] = stdout[:500]

    # 8. 建议
    if latest_ch == 0:
        result["recommendations"].append("→ 书籍工程为空，建议先执行开书流程")
    elif not next_ch:
        result["recommendations"].append(f"→ 第{latest_ch+1}章章纲缺失，建议先补纲")
    elif all(result["checks"].get(k, True) for k in ["latest_gate_passed", "next_outline_ready"]):
        result["recommendations"].append(f"→ 状态良好，可执行写第{next_ch}章")

    return result


def cmd_prepare(book_dir: Path, chapter: int, args) -> Dict[str, Any]:
    """prepare 命令 — 写前准备（带执行锁保护）"""
    from chapter_transaction import pending_transaction, recovery_command
    if pending_transaction(book_dir):
        return {"chapter": chapter, "steps": [], "all_ready": False,
                "error": "transaction_incomplete: " + recovery_command(book_dir)}
    # 获取执行锁
    ok, err = acquire_lock(book_dir, "prepare", chapter)
    if not ok:
        return {
            "chapter": chapter,
            "steps": [],
            "all_ready": False,
            "error": err,
        }
    try:
        result = _cmd_prepare_inner(book_dir, chapter, args)
        return result
    finally:
        release_lock(book_dir)


def _prepare_query_and_entity(book_dir: Path, chapter: int, brief: str) -> Tuple[Optional[str], Optional[str]]:
    """Extract a human-authored retrieval query and graph node from the target outline/brief."""
    outline_text = ""
    outline_dir = book_dir / "大纲"
    if outline_dir.exists():
        for path in outline_dir.glob("章纲_第*章*.md"):
            match = re.search(r"第\s*0*(\d+)\s*章", path.name)
            if match and int(match.group(1)) == chapter:
                outline_text = read_file_safe(path)
                break
    source = outline_text + "\n" + (brief or "")

    def value_for(labels: str) -> Optional[str]:
        match = re.search(r"(?:" + labels + r")\s*[：:]\s*([^\n#]+)", source)
        if not match:
            return None
        value = re.sub(r"^[\s>*-]+", "", match.group(1)).strip()
        return value or None

    query = value_for(r"本章(?:目标|概要|剧情|任务)|章节目标|核心冲突")
    if not query:
        section = re.search(r"^#{2,}\s*核心事件\s*$([\s\S]*?)(?=^#{1,}\s|\Z)", source, re.M)
        if section:
            for line in section.group(1).splitlines():
                candidate = re.sub(r"^[\s>*-]+", "", line).strip()
                if candidate and not (candidate.startswith("（") and candidate.endswith("）")):
                    query = candidate
                    break
    entity_value = value_for(r"关键实体|主要角色|出场角色|出场人物|实体")
    if not entity_value:
        section = re.search(r"^#{2,}\s*出场人物\s*$([\s\S]*?)(?=^#{1,}\s|\Z)", source, re.M)
        if section:
            match = re.search(r"(?:主要|次要|角色|人物)\s*[：:]\s*([^\n#]+)", section.group(1))
            entity_value = match.group(1).strip() if match else None
    entity_match = re.search(r"[\u4e00-\u9fff]{2,8}", entity_value or "")
    return query, entity_match.group(0) if entity_match else None


def _is_explicit_zero_match(returncode: int, stdout: str, stderr: str, graph: bool = False) -> bool:
    """Only known no-hit responses are nonblocking; invocation failures stay blocking."""
    output = (stdout or "") + "\n" + (stderr or "")
    if returncode == 1 and "未找到相关" in output:
        return True
    if graph and returncode == 0:
        try:
            return json.loads(stdout).get("matched") == []
        except (json.JSONDecodeError, AttributeError, TypeError):
            return False
    return False


def _skipped_prepare_step(name: str, reason: str, output: str = "") -> Dict[str, Any]:
    return {"name": name, "success": True, "status": "skipped", "nonblocking": True,
            "reason": reason, "output": output[:300]}


def _cmd_prepare_inner(book_dir: Path, chapter: int, args) -> Dict[str, Any]:
    """prepare 命令核心逻辑"""
    result = {
        "chapter": chapter,
        "steps": [],
    }

    # Step 1: 大纲锚点注入
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "outline_anchor.py",
        ["inject", str(book_dir), "--chapter", str(chapter)],
        book_dir
    )
    result["steps"].append({
        "name": "outline_anchor_inject",
        "success": rc == 0,
        "output": stdout[:300] if stdout else stderr[:300],
    })

    # Step 2: 锚点配额检查
    if hasattr(args, 'quota') and args.quota:
        rc, stdout, stderr = _resolve_facade("run_script", run_script)(
            "outline_anchor.py",
            ["check", str(book_dir), "--chapter", str(chapter), "--quota", args.quota],
            book_dir
        )
        result["steps"].append({
            "name": "quota_check",
            "success": rc == 0,
            "output": stdout[:300] if stdout else stderr[:300],
        })

    # Step 3: 上下文选取
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "context_manager.py",
        ["select", str(book_dir), "--chapter", str(chapter), "--brief"],
        book_dir
    )
    result["steps"].append({
        "name": "context_select",
        "success": rc == 0,
        "output": stdout if stdout else stderr,
    })
    if rc != 0:
        result["all_ready"] = False
        return result

    query, entity = _prepare_query_and_entity(book_dir, chapter, stdout)

    # Step 4: 实体检索（CLI 的查询参数是位置参数，不接受 --chapter）
    if not query:
        result["steps"].append(_skipped_prepare_step("entity_retrieval", "目标章章纲/brief 未提供查询"))
    else:
        rc, stdout, stderr = _resolve_facade("run_script", run_script)(
            "entity_index.py", ["semantic", str(book_dir), query], book_dir
        )
        if _is_explicit_zero_match(rc, stdout, stderr):
            result["steps"].append(_skipped_prepare_step("entity_retrieval", "实体检索零命中", stdout or stderr))
        else:
            result["steps"].append({
                "name": "entity_retrieval",
                "success": rc == 0,
                "output": stdout[:300] if stdout else stderr[:200],
            })

    # Step 5: 事件推荐
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "event_matrix.py",
        ["recommend", str(book_dir), "--chapter", str(chapter)],
        book_dir
    )
    result["steps"].append({
        "name": "event_recommend",
        "success": rc == 0,
        "output": stdout[:300] if stdout else stderr[:200],
    })

    # Step 6: 知识图谱查询（节点同样是位置参数）
    if not entity:
        result["steps"].append(_skipped_prepare_step("graph_query", "目标章章纲/brief 未提供实体"))
    else:
        rc, stdout, stderr = _resolve_facade("run_script", run_script)(
            "story_graph.py", ["query", str(book_dir), entity], book_dir
        )
        if _is_explicit_zero_match(rc, stdout, stderr, graph=True):
            result["steps"].append(_skipped_prepare_step("graph_query", "图谱查询零命中", stdout or stderr))
        else:
            result["steps"].append({
                "name": "graph_query",
                "success": rc == 0,
                "output": stdout[:300] if stdout else stderr[:200],
            })

    # Step 7: 情节建议（基于记忆的下一章方向参考）
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "plot_suggest.py",
        [str(book_dir), "--chapter", str(chapter)],
        book_dir
    )
    result["steps"].append({
        "name": "plot_suggest",
        "success": rc == 0,
        "output": stdout[:300] if stdout else stderr[:200],
    })

    result["all_ready"] = all(s["success"] for s in result["steps"])
    return result


def cmd_check(book_dir: Path, chapter: int, chapter_file: str) -> Dict[str, Any]:
    """check 命令 — 写后检查（带执行锁保护）"""
    # 获取执行锁
    ok, err = acquire_lock(book_dir, "check", chapter)
    if not ok:
        return {
            "chapter": chapter,
            "steps": [],
            "all_passed": False,
            "error": err,
        }
    try:
        result = _cmd_check_inner(book_dir, chapter, chapter_file)
        return result
    finally:
        release_lock(book_dir)


def _cmd_check_inner(book_dir: Path, chapter: int, chapter_file: str) -> Dict[str, Any]:
    """check 命令核心逻辑"""
    result = {
        "chapter": chapter,
        "steps": [],
    }

    # Step 1: 标点归一化检查
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "normalize_punct.py",
        [chapter_file, "--check"],
        book_dir
    )
    result["steps"].append({
        "name": "punct_check",
        "success": rc == 0,
        "output": stdout[:300] if stdout else stderr[:200],
    })

    # Step 2: 机器闸口
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "check_text.py",
        [chapter_file, "--min-chars", str(DEFAULT_MIN_CHARS), "--max-chars", str(DEFAULT_MAX_CHARS),
         "--ledger", str(book_dir / "追踪" / "伏笔台账.md"),
         "--current-chapter", str(chapter),
         "--gate-report"],
        book_dir
    )
    result["steps"].append({
        "name": "gate_check",
        "success": rc == 0,
        "output": stdout[:500] if stdout else stderr[:300],
    })

    # Step 3: 节奏配额检查
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "rhythm_guard.py",
        ["--chapter-file", chapter_file,
         "--quota", str(book_dir / "追踪" / "节奏配额.md")],
        book_dir
    )
    result["steps"].append({
        "name": "rhythm_check",
        "success": rc == 0,
        "output": stdout[:300] if stdout else stderr[:200],
    })

    # Step 3.5: 时间线一致性检查（倒退/跳跃/承诺/引用/分支）
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "timeline_manager.py",
        ["check", str(book_dir), "--chapter", str(chapter)],
        book_dir
    )
    result["steps"].append({
        "name": "timeline_check",
        "success": rc in (0, 1),  # 1 = 检出 WARN/ERROR（作为提示，不阻断本章）
        "output": stdout[:300] if stdout else stderr[:200],
    })

    # Step 4: 内容扩充建议
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "content_expander.py",
        ["analyze", chapter_file, "--target", "3000"],
        book_dir
    )
    result["steps"].append({
        "name": "content_expander",
        "success": rc == 0,
        "output": stdout[:300] if stdout else stderr[:200],
    })

    result["all_passed"] = result["steps"][1]["success"]  # gate_check 是关键
    return result


def cmd_track(book_dir: Path, chapter: int) -> Dict[str, Any]:
    """track 命令 — 不得绕过未完成的 chapter transaction。"""
    from chapter_transaction import TransactionError, pending_transaction, recovery_command, transaction_lock
    try:
        with transaction_lock(book_dir):
            if pending_transaction(book_dir):
                return {"chapter": chapter, "steps": [], "all_done": False,
                        "error": "transaction_incomplete: " + recovery_command(book_dir)}
            return _cmd_track_inner(book_dir, chapter)
    except (TransactionError, OSError) as exc:
        return {"chapter": chapter, "steps": [], "all_done": False, "error": str(exc)}


def _cmd_track_inner(book_dir: Path, chapter: int) -> Dict[str, Any]:
    """track 命令 — 追踪更新"""
    result = {
        "chapter": chapter,
        "steps": [],
    }

    # Step 1: 追踪格式校验
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "validate_tracking.py",
        [str(book_dir)],
        book_dir
    )
    result["steps"].append({
        "name": "tracking_validate",
        "success": rc == 0,
        "output": stdout[:300] if stdout else stderr[:200],
    })

    # Step 2: 实体索引更新
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "entity_index.py",
        ["build", str(book_dir)],
        book_dir
    )
    result["steps"].append({
        "name": "entity_index_build",
        "success": rc == 0,
        "output": stdout[:200] if stdout else stderr[:200],
    })

    # Step 2.5: RAG 索引重建（rich 索引：摘要/实体/情绪，供语义检索）
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "rag_retriever.py",
        ["build", str(book_dir)],
        book_dir
    )
    result["steps"].append({
        "name": "rag_index_build",
        "success": rc == 0,
        "output": stdout[:200] if stdout else stderr[:200],
    })

    # Step 3: 大纲锚点推进
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "outline_anchor.py",
        ["advance", str(book_dir), "--chapter", str(chapter)],
        book_dir
    )
    result["steps"].append({
        "name": "anchor_advance",
        "success": rc == 0,
        "output": stdout[:200] if stdout else stderr[:200],
    })

    # Step 4: 事件矩阵记录
    rc, stdout, stderr = _resolve_facade("run_script", run_script)(
        "event_matrix.py",
        ["record", str(book_dir), "--chapter", str(chapter)],
        book_dir
    )
    result["steps"].append({
        "name": "event_record",
        "success": rc == 0,
        "output": stdout[:200] if stdout else stderr[:200],
    })

    # Step 5: 知识图谱更新（每5章）
    if chapter % 5 == 0:
        rc, stdout, stderr = _resolve_facade("run_script", run_script)(
            "story_graph.py",
            ["build", str(book_dir)],
            book_dir
        )
        result["steps"].append({
            "name": "graph_build",
            "success": rc == 0,
            "output": stdout[:200] if stdout else stderr[:200],
        })

    result["all_done"] = all(s["success"] for s in result["steps"])
    return result


def cmd_report(book_dir: Path) -> str:
    """report 命令 — 进度报告"""
    lines = []
    lines.append("# 书籍工程进度报告")
    lines.append(f"\n生成时间：{time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"工程目录：{book_dir.name}")

    # 状态诊断
    status = cmd_status(book_dir, None)
    lines.append(f"\n## 基本状态")
    lines.append(f"- 最新章节：第{status['latest_chapter']}章")
    lines.append(f"- 下一章纲：第{status.get('next_chapter_with_outline', '?')}章")
    lines.append(f"- 门禁状态：{'✅ 通过' if status['checks'].get('latest_gate_passed') else '❌ 未通过'}")
    lines.append(f"- 超期伏笔：{status['checks'].get('overdue_foreshadows', 0)} 条")

    # 追踪同步
    tracking = status["checks"].get("tracking_sync", {})
    if tracking:
        lines.append(f"\n## 追踪文件同步")
        for name, synced in tracking.items():
            lines.append(f"- {name}：{'✅' if synced else '❌'}")

    # 建议
    if status["recommendations"]:
        lines.append(f"\n## 下一步建议")
        for rec in status["recommendations"]:
            lines.append(rec)

    # 正文章节列表
    text_dir = book_dir / "正文"
    if text_dir.exists():
        chapters = sorted(text_dir.glob("第*章*.md"))
        lines.append(f"\n## 已写章节（共{len(chapters)}章）")
        if chapters:
            # 只显示最近5章
            recent = chapters[-5:]
            for f in recent:
                lines.append(f"- {f.stem}")

    # 门禁历史
    gate_dir = book_dir / "追踪" / "门禁"
    if gate_dir.exists():
        gates = sorted(gate_dir.glob("gate_ch*.json"))
        passed = 0
        failed = 0
        for g in gates:
            try:
                data = json.loads(read_file_safe(g))
                if not isinstance(data, dict):
                    raise ValueError("gate history payload must be a JSON object")
                if data.get("passed"):
                    passed += 1
                else:
                    failed += 1
            except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
                print(f"[warn] skip unreadable gate history {g.name}: {exc}", file=sys.stderr)
        lines.append(f"\n## 门禁历史")
        lines.append(f"- 通过：{passed} 章")
        lines.append(f"- 未通过：{failed} 章")

    return "\n".join(lines)


def cmd_daily(book_dir: Path, num_chapters: int) -> Dict[str, Any]:
    """daily 命令 — 日更批量模式（带执行锁 + 快照保护）"""
    result = {
        "target_chapters": num_chapters,
        "completed": 0,
        "failed": 0,
        "chapters": [],
    }

    # 获取执行锁
    ok, err = acquire_lock(book_dir, "daily", find_latest_chapter(book_dir) + 1)
    if not ok:
        result["error"] = err
        return result

    # 创建快照（安全网）
    snapshot_ts = create_snapshot(book_dir)
    result["snapshot"] = snapshot_ts

    try:
        latest_ch = find_latest_chapter(book_dir)

        for i in range(num_chapters):
            target_ch = latest_ch + 1 + i
            ch_result = {"chapter": target_ch, "status": "pending"}

            # 1. 准备
            prep = _cmd_prepare_inner(book_dir, target_ch, None)
            if not prep.get("all_ready"):
                ch_result["status"] = "prepare_failed"
                ch_result["error"] = "写前准备失败"
                result["failed"] += 1
                result["chapters"].append(ch_result)
                break

            # 2. 写作（由 Agent 执行，这里只输出指引）
            ch_result["status"] = "ready_for_writing"
            ch_result["prepare_steps"] = len(prep["steps"])

            # 3. 检查（需要章节文件已生成）
            chapter_file = book_dir / "正文" / f"第{target_ch:03d}章_待写.md"
            if not chapter_file.exists():
                chapter_file = book_dir / "正文" / f"第{target_ch}章_待写.md"

            if chapter_file.exists():
                check_result = _cmd_check_inner(book_dir, target_ch, str(chapter_file))
                ch_result["check_passed"] = check_result.get("all_passed", False)

                if check_result.get("all_passed"):
                    # 4. 追踪更新
                    track_result = cmd_track(book_dir, target_ch)
                    ch_result["track_done"] = track_result.get("all_done", False)
                    ch_result["status"] = "completed"
                    result["completed"] += 1
                else:
                    ch_result["status"] = "check_failed"
                    result["failed"] += 1
                    break  # fail-fast：检查不过不继续下一章
            else:
                ch_result["status"] = "waiting_for_agent"
                ch_result["message"] = f"等待 Agent 写第{target_ch}章正文"

            result["chapters"].append(ch_result)

            # 如果还在等 Agent，不继续
            if ch_result["status"] in ["waiting_for_agent", "check_failed", "prepare_failed"]:
                break

        return result
    finally:
        release_lock(book_dir)


# =========================================================
# CLI
# =========================================================

def cmd_write(book_dir: Path, chapter: int, args) -> Dict[str, Any]:
    """write 命令 — 单章写作流程编排（prepare → [Agent写] → check → track）。

    机械部分（准备/检查/追踪）在一个锁内进程内串联，正文写作仍由 Agent 执行——
    编排器只做确定性闸口，不冒充写正文。
    """
    result = {"chapter": chapter, "status": "pending"}

    ok, err = acquire_lock(book_dir, "write", chapter)
    if not ok:
        result["error"] = err
        return result

    try:
        # 1. 写前准备
        prep = _cmd_prepare_inner(book_dir, chapter, args)
        result["prepare_ready"] = prep.get("all_ready", False)
        result["prepare_steps"] = len(prep.get("steps", []))
        if not prep.get("all_ready"):
            result["status"] = "prepare_failed"
            result["error"] = "写前准备失败"
            return result

        # 2. 写作（由 Agent 执行，此处仅定位正文文件）
        chapter_file = _find_chapter_file(book_dir, chapter)
        if chapter_file is None:
            result["status"] = "waiting_for_agent"
            result["message"] = f"等待 Agent 写第{chapter}章正文"
            return result

        # 3. 写后检查
        check = _cmd_check_inner(book_dir, chapter, str(chapter_file))
        result["check_passed"] = check.get("all_passed", False)
        if not check.get("all_passed"):
            result["status"] = "check_failed"
            return result

        # 4. 追踪更新
        track = cmd_track(book_dir, chapter)
        result["track_done"] = track.get("all_done", False)
        result["status"] = "completed"
        return result
    finally:
        release_lock(book_dir)
