# general-novel-skill

An agent skill (**v9.0.0**) for writing Chinese web fiction — both **long-form serials and complete short stories**.
For serials, prose and story state are committed together and every tracked fact must cite the chapter
it came from. Short stories follow a five-beat structure built around one emotion, one reversal and one
payoff. The de-slop pass is built to leave good sentences alone. Works with Claude Code, Codex, Cursor,
OpenCode and other clients that load skills.

The skill itself, its reference files and its sample book are written in Chinese. 中文说明见 [README.md](README.md)。

## What it is for

- **Continuity over hundreds of chapters.** Each chapter is a transaction: the prose and five tracking
  tables (chapter summaries, character state, foreshadowing ledger, timeline, pacing quota) are staged,
  validated and committed together, with rollback on failure. Each tracking change carries a verbatim
  excerpt that a script checks against the chapter.
- **Prose that does not read as machine-written.** Seven gates locate stock phrasing; edits are decided by
  what a sentence does, not by word frequency. The checker also flags the usual over-corrections:
  staccato fragments, one-line paragraphs, clusters of stock body reactions, and a narrator who explains
  the scene after it has played.
- **Picking a serial back up.** One command reports the last committed chapter, what is owed, and whether
  the next outline exists.
- **Outlines that stay put.** A chapter cannot enter the writing flow until its outline is locked.

## Getting started

Install with one command (needs Node.js 22.20+ and GitHub access):

```bash
npx skills add xiaoyuCR7/general-novel-skill
```

Alternatively, copy this repository into your client's skills directory (for Claude Code,
`~/.claude/skills/`), then ask, in Chinese, for a trial chapter. The skill asks for whatever is missing,
proposes a short outline, and writes a draft with one mechanical self-check. Say 「开书」 when you want
the full, transactional workflow.

## See it

- [`demo/看见倒计时的骑手/`](demo/README.md): a five-chapter sample serial written through
  the full workflow, with outlines, setting files and tracking tables.
- [`demo/deslop-before-after/`](demo/deslop-before-after/README.md): one scene before and after revision,
  with the checker output and a reason for every change.

## Short fiction

Besides serials, the skill writes **complete short stories** (4,000–30,000 characters) for platforms such
as Zhihu Salt, Fanqie Short and Qimao Short. A short is not a shrunken novel: it is built around
**one emotion, one reversal, one payoff**, using the five-beat structure in
[`workflow/short-story-loop.md`](references/workflow/short-story-loop.md) (hook → build → climax →
reversal → resolution), with a word budget per beat.

- **Emotion first.** Pick one of 意难平 / 甜 / 虐 / 爽 / 恐 before drafting, and match it to the platform
  (e.g. "虐" on Fanqie Short is a mismatch).
- **Flat, memorable characters.** Three tags each (want + obstacle + contrast), not full novel profiles.
- **Ending line by default.** Every finished short gets a closing line per
  [`craft/short-story-ending.md`](references/craft/short-story-ending.md); the rule is "end on an action,
  never a moral" — a summary kills the story.
- **Platform notes on demand.** Word-count ranges and tone per platform load only when needed.

Say 「写一篇番茄短篇」 or 「写个盐言故事」 to start one.

## Scope and limits

- 38 genre cards, 53 craft guides, 31 workflows (128 reference files total), and platform notes for major Chinese fiction platforms, loaded on demand.
- 48 standard-library Python scripts (Python 3.8+) verify mechanical contracts (`scripts/tests/run_tests.py` + `scripts/skill_contract.py`); they do not judge literary quality, and a passing gate is not a claim that a chapter is good.
- Optional tooling: offline installers ([`install.sh`](install.sh) / [`install.ps1`](install.ps1)), local editing workbench (`scripts/dashboard.py`), 29 MCP tools ([`mcp_server/README.md`](mcp_server/README.md)), and multi-agent editorial roles ([`assets/agents/README.md`](assets/agents/README.md)).
- The sample book is five chapters long and was drafted and checked by a single agent. It shows the workflow, not long-run consistency.

License: MIT.
