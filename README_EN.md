# general-novel-skill

An open-source agent skill (**v9.1.0**) for Chinese web fiction — **long-form serials and complete short stories** across Qidian (起点), Fanqie (番茄), Jinjiang (晋江), Feilu (飞卢), Zhihu Salt (知乎盐言), and Qimao Short (七猫短篇). Built with **42 pluggable genres**, **29 MCP tools**, and **zero-dependency Python 3.8+**. For serials, prose and five tracking tables commit together as a transaction with verbatim chapter excerpts; short stories run a five-beat arc ending on an action, not a moral.

[![Version](https://img.shields.io/badge/version-v9.1.0-2563eb)](CHANGELOG.md)
[![CI](https://github.com/xiaoyuCR7/general-novel-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/xiaoyuCR7/general-novel-skill/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.8%2B%20stdlib-3776ab)](#scope-and-limits)
[![Genres](https://img.shields.io/badge/genres-42%20pluggable-059669)](references/genres/INDEX.md)
[![MCP](https://img.shields.io/badge/MCP-29%20tools-7c3aed)](mcp_server/README.md)
[![Tests](https://img.shields.io/badge/tests-1294%20cases-0f766e)](#scope-and-limits)
[![License](https://img.shields.io/badge/license-MIT-64748b)](LICENSE)

The skill itself, its reference files, and its sample book are written in Chinese. 中文说明见 [README.md](README.md)。

## Install & start in 30 seconds

Requires Node.js 22.20+ and GitHub access (for offline/minimal installs or TRAE/Antigravity, use [`install.sh`](install.sh) or [`install.ps1`](install.ps1)):

```bash
npx skills add xiaoyuCR7/general-novel-skill
```

Paste one of these Chinese prompts into Claude Code, Codex, Cursor, or OpenCode:

- **Start a long-form serial**: `开书：男频都市异能，发番茄，先做选题定位、读者契约和前 3 章锁定章纲。`
- **Write a five-beat short story**: `写一篇知乎盐言短篇，8000 字左右，情绪选“意难平”，走五段式并在结尾给我一句点睛收尾。`
- **De-slop / revise a chapter**: `帮我给这一章去 AI 味：只修套路句和重复心理告知，保留我的对白节奏和钩子，输出修改理由。`

## Anti-AI-tone before / after

Seven mechanical gates locate cliché phrasing; edits are decided by whether a sentence does real work, preventing both AI clichés and over-edited fragments. Directly from [`references/craft/drafting-card.md`](references/craft/drafting-card.md) §6:

| Pattern | Before (AI-ish) | After (concrete action / fact) |
|---|---|---|
| `不是A，而是B` | `这不是门外执事的靴声，而是内门道靴。` | `停在门外的不是软靴——铁底道靴踩石的声音更沉。` |
| `一丝` | `他眼底闪过一丝冷意，嘴角微扬。` | `他把茶盏搁回案面，没再接那句问话。` |
| Stacked tension adverbs | `他猛地死死攥住账册，骤然回头。` | `他把账册按进胸口，转身时靴跟刮过青砖。` |

Full scene comparison (`blocking 9 → 0`, AI score `77.6 → 0.0`, with rationale for every edit and repro commands): [`demo/deslop-before-after/`](demo/deslop-before-after/README.md) ([`before.md`](demo/deslop-before-after/before.md) / [`after.md`](demo/deslop-before-after/after.md)).

## Live samples (`demo/`)

[`demo/看见倒计时的骑手/`](demo/README.md) is a five-chapter urban-ability serial (11,224 chars, all 5 chapters pass with 0 blocking issues):

- **Chapters**: [`Ch.1`](demo/看见倒计时的骑手/正文/第001章.md) · [`Ch.2`](demo/看见倒计时的骑手/正文/第002章.md) · [`Ch.3`](demo/看见倒计时的骑手/正文/第003章.md) · [`Ch.4`](demo/看见倒计时的骑手/正文/第004章.md) · [`Ch.5`](demo/看见倒计时的骑手/正文/第005章.md)
- **Tracking ledgers**: [`Foreshadowing`](demo/看见倒计时的骑手/追踪/伏笔台账.md) · [`Timeline`](demo/看见倒计时的骑手/追踪/时间线.md) · [`Character State`](demo/看见倒计时的骑手/追踪/角色状态.md) · [`Chapter Summary`](demo/看见倒计时的骑手/追踪/章节摘要.md) · [`Pacing Quota`](demo/看见倒计时的骑手/追踪/节奏配额.md)
- **De-slop demo**: [`demo/deslop-before-after/README.md`](demo/deslop-before-after/README.md)

## Double-blind benchmark summary

In a 2026-12-17 multi-round double-blind evaluation across **4 prompts × 6 open-source novel skills** (**24 blind samples, 17,894 chars**), `general-novel-skill` v8.3.0 (`6942e19`) ranked **#2 overall (8.68)**, 0.02 behind `oh-story-claudecode` (**8.70**), and ranked **#1** in two sub-categories:

- **Long-form continuity**: **8.85 (#1 / 6)** — transactional tracking with verbatim chapter citations.
- **Literary anti-AI-tone**: **8.45 (#1 / 6)** — seven gates with minimal-edit discipline.

`v9.0.0` (`a1928bc`) has since landed all 5 P0–P2 benchmark-driven optimizations: span-aware `is_whitelisted`, `drafting-card.md` §6 bad→good contrasts & speaker-turn dialogue splitting, 24–42 char dialogue-run calibration (`--max-avg-para 42`), coaxial retention diagnostics & four-tier pacing, `slice_genre_pack.py`, narration-only `--check-abstract-words`, and volume pacing quota locks (`anti_resolution_guard.py pacing`).

> Small-sample blind testing does not replace reader retention data or multi-hundred-chapter serialization.

## Delivery & export workflow

This repository includes a zero-dependency TXT/Markdown exporter CLI (`scripts/export_book.py` / `novel-cli.py export`; `.epub` conversion remains external). The verified delivery path is:

1. **Final checks**: Chapters live as clean UTF-8 Markdown files (`正文/第001章.md`, `第002章.md`, ...), checked with `scripts/resume.py`, `scripts/check_text.py --gate-report`, `scripts/validate_tracking.py`, and `scripts/timeline_manager.py check`.
2. **Publishing pack & cover brief**: [`references/workflow/publishing-pack.md`](references/workflow/publishing-pack.md) produces titles, mobile short/long synopses, tags, selling points, content warnings, and a structured cover brief. Cover images are only generated when explicitly requested and an image tool is available; otherwise the workflow explicitly reports no image was generated.
3. **Export TXT / Markdown (built-in CLI)**: Run `python scripts/export_book.py --book "demo/看见倒计时的骑手" --format txt --toc` (or `python novel-cli.py export --book "demo/看见倒计时的骑手" --format md --toc --chapters 1-3`) to merge chapters in natural order (including volume subdirectories) into `<book>/导出/` for pasting into Qidian / Fanqie / Jinjiang / Zhihu Salt. Use Pandoc / Calibre externally if you need `.epub` bundles.

## Scope and limits

- 42 pluggable genre cards, 53 craft guides, 31 workflows (132 reference files total), loaded on demand.
- 49 standard-library Python scripts (Python 3.8+) verify mechanical contracts (`scripts/tests/run_tests.py` + `scripts/skill_contract.py`); they do not judge literary quality, and a passing gate is not a claim that a chapter is good.
- Optional tooling: offline installers ([`install.sh`](install.sh) / [`install.ps1`](install.ps1)), local editing workbench (`scripts/dashboard.py`), 29 MCP tools ([`mcp_server/README.md`](mcp_server/README.md)), and multi-agent editorial roles ([`assets/agents/README.md`](assets/agents/README.md)).
- The sample book is five chapters long and was drafted and checked by a single agent. It shows the workflow, not long-run consistency.

License: MIT.
