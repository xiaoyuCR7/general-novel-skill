"""IO, text, and observation helpers for quality_score."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .constants import GRADE_THRESHOLDS, SCORE_LIMITATIONS, SCORE_SCOPE

def read_text(path: Path) -> Optional[str]:
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return f.read()
    except (FileNotFoundError, PermissionError, OSError):
        return None


def count_chars(text: str) -> Tuple[int, int]:
    non_ws = len(re.sub(r"\s+", "", text))
    cjk = len(re.findall(r"[\u4e00-\u9fff\u3400-\u4dbf]", text))
    return non_ws, cjk


def split_paragraphs(text: str) -> List[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paras:
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        return lines
    return paras


def split_sentences(text: str) -> List[str]:
    sentences = re.split(r"[。！？!?…\n]+", text)
    return [s.strip() for s in sentences if s.strip()]


def extract_dialogue(text: str) -> str:
    """提取对话内容（成对引号内，避免误抓相邻对话之间的叙述）。"""
    matches = re.findall(r'“([^”]+)”|「([^」]+)」|『([^』]+)』|"([^"]+)"', text)
    quotes = [next(g for g in m if g) for m in matches if any(m)]
    return "\n".join(quotes)


def clamp_score(score: float) -> float:
    return max(0.0, min(100.0, score))


def get_grade(total: float) -> Tuple[str, str]:
    for threshold, grade, label in GRADE_THRESHOLDS:
        if total >= threshold:
            return grade, label
    return "F", "统计极低分段"


def observation_boundary() -> Dict[str, Any]:
    """本工具没有执行其他审核；旧报告缺少状态时也不能从分数推断。"""
    return {
        "score_scope": SCORE_SCOPE,
        "limitations": SCORE_LIMITATIONS,
        "semantic_review": {
            "status": "not_run", "judgment": None,
            "reason": "本工具未执行语义复核；需结合原文证据、人物选择、因果和场景功能另行审阅。",
        },
        "machine_gates": {
            "status": "not_run", "checks": [],
            "reason": "本工具未执行独立机器门禁；局部词表和统计阈值不等同于门禁校验。",
        },
    }


def statistical_issue(issue: str) -> str:
    """旧 JSON 的情绪提示仅转为统计说明，不修改源文件。"""
    return (issue.replace("情感冲击力", "情绪词与动作词统计")
            .replace("情绪密度过低", "情绪词命中密度处于统计低值，需结合场景意图复核")
            .replace("动作描写过少", "动作词表命中处于统计低值，不代表缺少有效动作描写"))


def load_json(path: Path) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None
