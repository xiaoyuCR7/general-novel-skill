#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""skill_packager.py — 微Skill打包器 + 多平台Plugin生成器（企业级能力）。

功能：
  1. 微Skill打包：将长小说Skill拆成独立的微Skill，每个聚焦一个功能
  2. 多平台Plugin生成：为不同平台生成适配的plugin包

当前支持的平台：
  - claude_skill    — Claude Desktop Skill（SKILL.md + pyproject）
  - cursor_skill     — Cursor Rule（.cursorrules 格式）
  - trae_skill       — Trae Skill（与当前格式兼容）
  - vscode_snippet   — VSCode Code Snippets

用法：
  # 打包成微Skill
  python scripts/skill_packager.py list-micro-skills
  python scripts/skill_packager.py package-micro --skill quality_checker --output dist/

  # 生成多平台Plugin
  python scripts/skill_packager.py list-platforms
  python scripts/skill_packager.py generate-plugin --platform claude_skill --output dist/
  python scripts/skill_packager.py generate-all --output dist/
"""

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# 让脚本能导入同目录的模块
_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import common
import config

# =============================================================================
# 微Skill定义
# =============================================================================

# 每个微Skill对应一个独立的能力，可以单独发布
# 打包忽略规则：排除测试目录与缓存文件
_PLUGIN_COPY_IGNORE = shutil.ignore_patterns(
    "tests", "__pycache__", "*.pyc", "*.pyo", ".pytest_cache"
)

MICRO_SKILLS = {
    "quality_checker": {
        "name": "小说质量检查器",
        "description": "7 Gate门禁检查、AI味检测、风格指纹分析",
        "scripts": ["check_text.py", "style_fingerprint.py", "static_check.py"],
        "packages": ["text_checks"],
        "entry_script": "check_text.py",
        "docs": ["references/craft/anti-ai-style.md", "references/craft/quality-checklist.md"],
        "category": "quality",
    },
    "outline_manager": {
        "name": "大纲管理器",
        "description": "生成/锚定大纲，知识图谱与级联影响分析",
        "scripts": ["outline_anchor.py", "story_graph.py"],
        "packages": ["story_graph_pkg"],
        "entry_script": "outline_anchor.py",
        "docs": ["references/workflow/outline-system.md", "references/craft/outline-safety.md"],
        "category": "outline",
    },
    "entity_rag": {
        "name": "实体索引与RAG",
        "description": "人物/地点/事件索引，BM25检索，实体召回",
        "scripts": ["entity_index.py", "rag_retriever.py"],
        "entry_script": "entity_index.py",
        "docs": ["references/workflow/chapter-loop.md"],
        "category": "knowledge",
    },
    "rhythm_engine": {
        "name": "节奏引擎",
        "description": "节奏配额检查、节拍表生成、事件矩阵",
        "scripts": ["rhythm_guard.py", "beat_sheet_generator.py", "event_matrix.py"],
        "packages": ["beat_sheet_pkg"],
        "entry_script": "rhythm_guard.py",
        "docs": ["references/craft/pacing-and-hooks.md", "references/craft/reverse-brake.md"],
        "category": "rhythm",
    },
    "context_manager": {
        "name": "上下文管理器",
        "description": "创作上下文打包、前情摘要、实体状态",
        "scripts": ["context_manager.py"],
        "packages": ["context_pkg"],
        "entry_script": "context_manager.py",
        "docs": ["references/workflow/task-router.md"],
        "category": "context",
    },
    "benchmark_system": {
        "name": "拆文与风格库系统",
        "description": "对标书拆解、文风提取与跨书风格库",
        "scripts": ["deconstruct.py", "style_library.py", "style_fingerprint.py"],
        "entry_script": "deconstruct.py",
        "docs": ["references/workflow/deconstruct.md", "references/workflow/style-library.md"],
        "category": "benchmark",
    },
    "adaptive_engine": {
        "name": "自适应写作引擎",
        "description": "根据作者状态动态调整写作策略",
        "scripts": ["adaptive_engine.py"],
        "entry_script": "adaptive_engine.py",
        "docs": [],
        "category": "adaptive",
    },
    "dashboard": {
        "name": "创作工作台",
        "description": "本地Web Dashboard，可视化创作数据",
        "scripts": ["dashboard.py", "chapter_transaction.py"],
        "entry_script": "dashboard.py",
        "docs": ["references/workflow/dashboard-workbench.md"],
        "category": "ui",
    },
}


def list_micro_skills() -> List[str]:
    """列出所有可用的微Skill。"""
    return list(MICRO_SKILLS.keys())


def get_micro_skill(skill_id: str) -> Optional[Dict[str, Any]]:
    """获取微Skill定义。"""
    return MICRO_SKILLS.get(skill_id)


# =============================================================================
# 平台定义
# =============================================================================

PLATFORMS = {
    "claude_skill": {
        "name": "Claude Desktop Skill",
        "description": "Claude Desktop / Claude Code 原生Skill格式",
        "output_name": "general-novel-skill-claude",
    },
    "cursor_skill": {
        "name": "Cursor Rules",
        "description": "Cursor IDE 的 .cursorrules 规则文件",
        "output_name": "general-novel-skill-cursor",
    },
    "trae_skill": {
        "name": "Trae Skill",
        "description": "Trae IDE 的Skill格式（与当前格式一致）",
        "output_name": "general-novel-skill-trae",
    },
    "vscode_snippet": {
        "name": "VSCode Snippets",
        "description": "VSCode 代码片段（.code-snippets）",
        "output_name": "general-novel-skill-vscode",
    },
}


def list_platforms() -> List[str]:
    """列出所有支持的平台。"""
    return list(PLATFORMS.keys())


# =============================================================================
# 微Skill打包
# =============================================================================

def package_micro_skill(skill_id: str, output_dir: Path,
                         skill_root: Path) -> Path:
    """将单个微Skill打包到输出目录。

    返回生成的目录路径。
    """
    skill_def = get_micro_skill(skill_id)
    if not skill_def:
        raise ValueError(f"未知的微Skill: {skill_id}")

    # 创建输出目录
    skill_dir = output_dir / f"micro-{skill_id}"
    skill_dir.mkdir(parents=True, exist_ok=True)

    # 复制脚本（带依赖）
    scripts_dir = skill_dir / "scripts"
    scripts_dir.mkdir(exist_ok=True)

    # 必需的依赖
    deps = ["common.py", "logger.py", "config.py"]
    for dep in deps:
        src = skill_root / "scripts" / dep
        if src.exists():
            shutil.copy2(src, scripts_dir / dep)

    # Skill自己的脚本
    for script_name in skill_def["scripts"]:
        src = skill_root / "scripts" / script_name
        if not src.exists():
            raise FileNotFoundError(f"微Skill {skill_id} 缺少脚本: {src}")
        shutil.copy2(src, scripts_dir / script_name)

    # Skill依赖的本地子包（如 text_checks/）
    for pkg_name in skill_def.get("packages", []):
        src = skill_root / "scripts" / pkg_name
        if not src.is_dir():
            raise FileNotFoundError(f"微Skill {skill_id} 缺少子包: {src}")
        shutil.copytree(
            src,
            scripts_dir / pkg_name,
            dirs_exist_ok=True,
            ignore=_PLUGIN_COPY_IGNORE,
        )

    # 复制声明的参考文档
    for doc_rel in skill_def.get("docs", []):
        doc_src = skill_root / doc_rel
        if not doc_src.exists():
            raise FileNotFoundError(f"微Skill {skill_id} 缺少文档: {doc_src}")
        doc_dst = skill_dir / doc_rel
        doc_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(doc_src, doc_dst)

    # 复制资源
    assets_src = skill_root / "assets"
    if assets_src.exists():
        shutil.copytree(assets_src, skill_dir / "assets", dirs_exist_ok=True, ignore=_PLUGIN_COPY_IGNORE)

    # 生成SKILL.md
    skill_md = _generate_micro_skill_md(skill_id, skill_def)
    common.write_text(skill_dir / "SKILL.md", skill_md)

    # 生成README
    readme = _generate_micro_readme(skill_id, skill_def)
    common.write_text(skill_dir / "README.md", readme)

    return skill_dir


def _generate_micro_skill_md(skill_id: str, skill_def: Dict[str, Any]) -> str:
    """为微Skill生成SKILL.md。"""
    entry = skill_def["entry_script"]
    lines = [
        f"# {skill_def['name']}（微Skill）",
        f"",
        f"{skill_def['description']}",
        f"",
        f"## 快速开始",
        f"",
        f"```bash",
        f"python scripts/{entry} --help",
        f"```",
        f"",
        f"## 功能模块",
        f"",
    ]
    for s in skill_def["scripts"]:
        lines.append(f"- `{s}`")
    lines.append(f"")
    lines.append(f"## 依赖")
    lines.append(f"")
    lines.append(f"- Python 3.8+（仅标准库）")
    lines.append(f"- common.py / logger.py / config.py（已包含）")
    lines.append(f"")
    if skill_def["docs"]:
        lines.append(f"## 文档")
        lines.append(f"")
        for d in skill_def["docs"]:
            lines.append(f"- {d}")
        lines.append(f"")
    return "\n".join(lines)


def _generate_micro_readme(skill_id: str, skill_def: Dict[str, Any]) -> str:
    """为微Skill生成README。"""
    return f"""# {skill_def['name']}

> 属于 general-novel-skill 系列的微Skill

{skill_def['description']}

## 安装

将本目录复制到你的Skills目录即可。

## 使用

```bash
python scripts/{skill_def['entry_script']} --help
```

## 相关微Skill

- quality_checker — 质量检查
- outline_manager — 大纲管理
- entity_rag — 实体索引与RAG
- rhythm_engine — 节奏引擎
- context_manager — 上下文管理
- benchmark_system — 对标系统
- adaptive_engine — 自适应写作
- dashboard — 创作工作台
"""


# =============================================================================
# 多平台Plugin生成
# =============================================================================

def generate_plugin(platform: str, output_dir: Path, skill_root: Path) -> Path:
    """为指定平台生成Plugin。

    返回生成的目录路径。
    """
    if platform not in PLATFORMS:
        raise ValueError(f"不支持的平台: {platform}")

    plat_info = PLATFORMS[platform]
    plugin_dir = output_dir / plat_info["output_name"]
    plugin_dir.mkdir(parents=True, exist_ok=True)

    if platform == "claude_skill":
        _generate_claude_skill(plugin_dir, skill_root)
    elif platform == "cursor_skill":
        _generate_cursor_rules(plugin_dir, skill_root)
    elif platform == "trae_skill":
        _generate_trae_skill(plugin_dir, skill_root)
    elif platform == "vscode_snippet":
        _generate_vscode_snippets(plugin_dir, skill_root)

    return plugin_dir


def _generate_claude_skill(plugin_dir: Path, skill_root: Path):
    """生成Claude Desktop Skill格式。"""
    # 复制整个scripts目录
    scripts_src = skill_root / "scripts"
    if scripts_src.exists():
        shutil.copytree(scripts_src, plugin_dir / "scripts", dirs_exist_ok=True, ignore=_PLUGIN_COPY_IGNORE)

    # 复制SKILL.md（Claude的核心）
    skill_md_src = skill_root / "SKILL.md"
    if skill_md_src.exists():
        shutil.copy2(skill_md_src, plugin_dir / "SKILL.md")

    # 复制assets、references和.claude-plugin清单
    for subdir in ("assets", "references", ".claude-plugin"):
        src = skill_root / subdir
        if src.exists():
            shutil.copytree(src, plugin_dir / subdir, dirs_exist_ok=True, ignore=_PLUGIN_COPY_IGNORE)

    # 生成pyproject.toml（Claude推荐）
    pyproject = f"""[project]
name = "general-novel-skill"
version = "{config.SKILL_VERSION}"
description = "中文网文与短篇小说可恢复创作系统"
requires-python = ">=3.8"
dependencies = []  # 零依赖，仅标准库

[build-system]
requires = ["setuptools>=61.0"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["scripts"]
"""
    common.write_text(plugin_dir / "pyproject.toml", pyproject)

    # 生成安装说明
    install = f"""# Claude Desktop Skill 安装

1. 将本目录复制到 Claude Skills 目录：
   - macOS: ~/Library/Application Support/Claude/Skills/
   - Windows: %APPDATA%\\Claude\\Skills\\
2. 重启 Claude Desktop
3. 在Skill列表中找到 "general-novel-skill"

## 使用

在对话中说：
- "帮我初始化一本小说"
- "检查这一章的质量"
- "给我生成一个大纲"
"""
    common.write_text(plugin_dir / "INSTALL_CLAUDE.md", install)


def _generate_cursor_rules(plugin_dir: Path, skill_root: Path):
    """生成Cursor Rules格式（.cursorrules）。"""
    # 复制核心脚本与参考文档
    for subdir in ("scripts", "references", "assets"):
        src = skill_root / subdir
        if src.exists():
            shutil.copytree(src, plugin_dir / subdir, dirs_exist_ok=True, ignore=_PLUGIN_COPY_IGNORE)

    # 生成.cursorrules文件（Cursor原生格式）
    skill_md_src = skill_root / "SKILL.md"
    skill_content = common.read_text(skill_md_src) if skill_md_src.exists() else ""

    # 提取关键指令生成.cursorrules
    cursor_rules = f"""# General Novel Skill — Cursor Rules

## 角色
你是资深AI Agent工程师和金牌小说创作者，精通长篇网络小说与短篇创作的工程化工作流。

## 核心入口（SKILL.md）
{skill_content if skill_content else '（见SKILL.md完整内容）'}

## 常用命令参考
```bash
python scripts/init_book.py "书名" --genre 玄幻 --platform 番茄
python scripts/resume.py "书名目录"
python scripts/chapter_transaction.py prepare "书名目录" --chapter 38
python scripts/check_text.py "书名目录/正文/第038章.md" --gate-report --gate-state
python novel-cli.py dashboard "书名目录"
```

## 当用户请求写小说相关内容时
1. 先按 SKILL.md 路由，并读 `references/workflow/session-invariants.md`
2. 已有书籍工程必须跑 `resume.py` 过欠账门并走章事务
3. 遵循 7 Gate 质量检查与 `tracking_delta.py` 出处核对
4. 节奏档位与冷却通过 `rhythm_guard.py` 预检与门禁验证
"""
    common.write_text(plugin_dir / ".cursorrules", cursor_rules)

    # 同时放一份SKILL.md
    if skill_md_src.exists():
        shutil.copy2(skill_md_src, plugin_dir / "SKILL.md")

    # 安装说明
    install = f"""# Cursor Rules 安装

1. 将 `.cursorrules` 文件复制到你的项目根目录
2. 或者复制到 Cursor 的全局规则目录
3. 重启 Cursor

## 使用

打开 Cursor，它会自动读取 .cursorrules 文件。
在对话中可以直接说：
- "帮我写一章"
- "检查一下这章的质量"
- "生成一个大纲"
"""
    common.write_text(plugin_dir / "INSTALL_CURSOR.md", install)


def _generate_trae_skill(plugin_dir: Path, skill_root: Path):
    """生成Trae Skill格式（与当前格式一致）。"""
    # 基本就是整个项目的精简版
    for subdir in ("scripts", "references", "assets"):
        src = skill_root / subdir
        if src.exists():
            shutil.copytree(src, plugin_dir / subdir, dirs_exist_ok=True, ignore=_PLUGIN_COPY_IGNORE)

    for f in ["SKILL.md", "skill.json", "novel-cli.py"]:
        src = skill_root / f
        if src.exists():
            shutil.copy2(src, plugin_dir / f)

    install = f"""# Trae Skill 安装

1. 将本目录复制到 Trae Skills 目录
2. 在 Trae 中刷新 Skill 列表
3. 启用 general-novel-skill

## 使用

在对话中 @general-novel-skill 或直接说：
- "初始化一本小说"
- "检查质量"
- "生成大纲"
"""
    common.write_text(plugin_dir / "INSTALL_TRAE.md", install)


def _generate_vscode_snippets(plugin_dir: Path, skill_root: Path):
    """生成VSCode代码片段格式。"""
    # 提取常用的写作片段模板
    snippets = {}

    # 初始化书籍
    snippets["ln-init-book"] = {
        "prefix": ["ln-init", "novel-init"],
        "body": [
            "# ${1:书名}",
            "",
            "## 基本信息",
            "- 类型：${2:玄幻/都市/科幻...}",
            "- 平台：${3:起点/番茄/晋江...}",
            "- 目标字数：${4:100万}",
            "- 预计章数：${5:250}",
            "",
            "## 核心卖点",
            "${6:一句话说明这本书的独特之处}",
            "",
            "## 主角设定",
            "### ${7:主角名}",
            "- 身份：${8:}",
            "- 性格：${9:}",
            "- 核心矛盾：${10:}",
        ],
        "description": "初始化一本小说的基本信息",
    }

    # 章节模板
    snippets["ln-chapter-template"] = {
        "prefix": ["ln-chapter", "novel-chapter"],
        "body": [
            "# 第${1:001}章_${2:章节标题}",
            "",
            "<!-- 本章目标：${3:推进什么剧情} -->",
            "<!-- 关键事件：${4:发生了什么} -->",
            "<!-- 本章钩子：${5:结尾留什么悬念} -->",
            "",
            "${0:正文内容}",
        ],
        "description": "小说章节模板（含元信息注释）",
    }

    # 对话模板
    snippets["ln-dialogue"] = {
        "prefix": ["ln-dialog", "novel-dialog"],
        "body": [
            "\"${1:台词}\"${2:, ${3:动作/神态}}。",
        ],
        "description": "小说对话片段",
    }

    # 场景切换
    snippets["ln-scene-break"] = {
        "prefix": ["ln-break", "scene-break"],
        "body": [
            "",
            "——— ${1:时间/地点变化} ———",
            "",
        ],
        "description": "场景切换分隔符",
    }

    # 大纲节点
    snippets["ln-outline-node"] = {
        "prefix": ["ln-outline", "outline-node"],
        "body": [
            "## ${1:章节号}. ${2:标题}",
            "- **场景**：${3:地点/时间}",
            "- **POV**：${4:视角人物}",
            "- **核心事件**：${5:发生了什么}",
            "- **人物弧线**：${6:角色有什么变化}",
            "- **伏笔**：${7:埋设/回收什么伏笔}",
            "- **结尾钩子**：${8:留下什么悬念}",
        ],
        "description": "单章大纲节点模板",
    }

    # 人物卡
    snippets["ln-character-card"] = {
        "prefix": ["ln-char", "character-card"],
        "body": [
            "### ${1:人物名}",
            "- **身份**：${2:社会地位/职业}",
            "- **年龄**：${3:}",
            "- **外貌**：${4:标志性特征}",
            "- **性格**：${5:3个核心特质}",
            "- **动机**：${6:想要什么}",
            "- **秘密**：${7:隐藏了什么}",
            "- **人物弧线**：${8:从A到B的变化}",
            "- **关系网**：",
            "  - ${9:与主角的关系}",
        ],
        "description": "人物设定卡片模板",
    }

    common.write_json(plugin_dir / "general-novel-skill.code-snippets", snippets)

    # 使用说明
    install = f"""# VSCode Snippets 安装

1. 打开 VSCode
2. 按 `Ctrl+Shift+P` (Windows) / `Cmd+Shift+P` (Mac)
3. 输入 "Configure User Snippets"
4. 选择 "markdown.json" 或 "新建全局代码片段文件"
5. 将 `general-novel-skill.code-snippets` 的内容粘贴进去

## 可用片段

| 触发词 | 功能 |
|--------|------|
| ln-init | 初始化小说基本信息 |
| ln-chapter | 章节模板（含元信息） |
| ln-dialog | 对话片段 |
| ln-break | 场景切换分隔符 |
| ln-outline | 单章大纲节点 |
| ln-char | 人物设定卡片 |
"""
    common.write_text(plugin_dir / "INSTALL_VSCODE.md", install)


# =============================================================================
# 主入口
# =============================================================================

def main():
    # Windows 中文控制台默认 GBK 输出，在 Git Bash 等 UTF-8 终端下会乱码；统一按 UTF-8 输出
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError):
            pass
    ap = argparse.ArgumentParser(
        description="微Skill打包器 + 多平台Plugin生成器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 微Skill
  python scripts/skill_packager.py list-micro-skills
  python scripts/skill_packager.py package-micro --skill quality_checker --output dist/

  # 多平台Plugin
  python scripts/skill_packager.py list-platforms
  python scripts/skill_packager.py generate-plugin --platform claude_skill --output dist/
  python scripts/skill_packager.py generate-all --output dist/
""",
    )
    sub = ap.add_subparsers(dest="command", required=True)

    # list-micro-skills
    p_lm = sub.add_parser("list-micro-skills", help="列出所有微Skill")

    # package-micro
    p_pm = sub.add_parser("package-micro", help="打包单个微Skill")
    p_pm.add_argument("--skill", required=True, help="微Skill ID")
    p_pm.add_argument("--output", default="dist", help="输出目录")

    # list-platforms
    p_lp = sub.add_parser("list-platforms", help="列出支持的平台")

    # generate-plugin
    p_gp = sub.add_parser("generate-plugin", help="生成指定平台的Plugin")
    p_gp.add_argument("--platform", required=True, help="平台名称")
    p_gp.add_argument("--output", default="dist", help="输出目录")

    # generate-all
    p_ga = sub.add_parser("generate-all", help="生成所有平台的Plugin")
    p_ga.add_argument("--output", default="dist", help="输出目录")

    args = ap.parse_args()
    skill_root = _SCRIPT_DIR.parent
    output_dir = Path(args.output).resolve() if hasattr(args, "output") else Path("dist")
    if args.command in ("package-micro", "generate-plugin", "generate-all"):
        output_dir.mkdir(parents=True, exist_ok=True)

    if args.command == "list-micro-skills":
        for sid in list_micro_skills():
            s = get_micro_skill(sid)
            print(f"  {sid:20s} — {s['name']:12s}  {s['description']}")
        print(f"\n共 {len(MICRO_SKILLS)} 个微Skill")

    elif args.command == "package-micro":
        path = package_micro_skill(args.skill, output_dir, skill_root)
        print(f"✅ 微Skill已打包: {path}")

    elif args.command == "list-platforms":
        for pid in list_platforms():
            p = PLATFORMS[pid]
            print(f"  {pid:20s} — {p['name']:25s}  {p['description']}")
        print(f"\n共 {len(PLATFORMS)} 个平台")

    elif args.command == "generate-plugin":
        path = generate_plugin(args.platform, output_dir, skill_root)
        print(f"✅ {PLATFORMS[args.platform]['name']} Plugin已生成: {path}")

    elif args.command == "generate-all":
        for pid in list_platforms():
            path = generate_plugin(pid, output_dir, skill_root)
            print(f"✅ {PLATFORMS[pid]['name']}: {path}")
        print(f"\n全部 {len(PLATFORMS)} 个平台Plugin已生成到: {output_dir}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
