# general-novel-skill

写长篇网文与短篇小说的开源 agent skill（**v9.1.0**）：面向**起点、番茄、晋江、飞卢、知乎盐言、七猫短篇**，内置 **42 个可插拔题材**、**29 个 MCP tools**，零第三方依赖（纯 Python 3.8+）。长篇正文与五张追踪表同一事务提交，每条设定变更都附正文原文摘录；短篇走五段式，以情绪和反转收尾。

[![Version](https://img.shields.io/badge/version-v9.1.0-2563eb)](CHANGELOG.md)
[![CI](https://github.com/xiaoyuCR7/general-novel-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/xiaoyuCR7/general-novel-skill/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.8%2B%20stdlib-3776ab)](#安装)
[![Genres](https://img.shields.io/badge/genres-42%20pluggable-059669)](references/genres/INDEX.md)
[![MCP](https://img.shields.io/badge/MCP-29%20tools-7c3aed)](mcp_server/README.md)
[![Tests](https://img.shields.io/badge/tests-1308%20cases-0f766e)](#测试套件scriptstests)
[![License](https://img.shields.io/badge/license-MIT-64748b)](LICENSE)

English version: [README_EN.md](README_EN.md)（英文简介；skill 本体、参考文档与示例作品均为中文）

## 一行安装，直接开写

需要 Node.js 22.20+ 且能访问 GitHub（离线 / 精简 / TRAE / Antigravity 请看文末「[安装](#安装)」）：

```bash
npx skills add xiaoyuCR7/general-novel-skill
```

装好后在 Claude Code、Codex、Cursor、OpenCode 等客户端里直接复制下面任一句开写：

- **长篇开书**：`开书：男频都市异能，发番茄，先做选题定位、读者契约和前 3 章锁定章纲。`
- **短篇五段式**：`写一篇知乎盐言短篇，8000 字左右，情绪选“意难平”，走五段式并在结尾给我一句点睛收尾。`
- **去 AI 味修订**：`帮我给这一章去 AI 味：只修套路句和重复心理告知，保留我的对白节奏和钩子，输出修改理由。`

只想先看手感不想建工程？说「先写一章看看：都市异能，外卖骑手能看见别人头顶的寿命倒计时。」即可走 [`references/workflow/quick-start.md`](references/workflow/quick-start.md) 的轻量试写模式（五个问题 → 迷你章纲 → 草稿 + 一次机器自检，标「草稿，未入事务」）。

## 去 AI 味前后对照

7 道闸口先定位高频套路腔，再按“这句有没有用”最小修复，不把好句子改碎。下面直接摘自 [`references/craft/drafting-card.md`](references/craft/drafting-card.md) 第 6 节：

| 高频滑词 | 反例（AI 腔） | 正例（具体动作 / 事实） |
|---|---|---|
| 「不是A，而是B」 | `这不是门外执事的靴声，而是内门道靴。` | `停在门外的不是软靴——铁底道靴踩石的声音更沉。` |
| 「一丝」 | `他眼底闪过一丝冷意，嘴角微扬。` | `他把茶盏搁回案面，没再接那句问话。` |
| 高压动作副词 | `他猛地死死攥住账册，骤然回头。` | `他把账册按进胸口，转身时靴跟刮过青砖。` |

完整样稿（同一场戏 `blocking 9 → 0`、AI 味分数 `77.6 → 0.0`，附逐处修改理由和复现命令）见 [`demo/deslop-before-after/`](demo/deslop-before-after/README.md)（[`before.md`](demo/deslop-before-after/before.md) / [`after.md`](demo/deslop-before-after/after.md)）。

## 示例作品直达

[`demo/看见倒计时的骑手/`](demo/README.md) 是用完整事务流程写出来的五章都市异能连载（共 11,224 字，门禁 `blocking` 均为 0）：

- **正文**：[`第001章`](demo/看见倒计时的骑手/正文/第001章.md) · [`第002章`](demo/看见倒计时的骑手/正文/第002章.md) · [`第003章`](demo/看见倒计时的骑手/正文/第003章.md) · [`第004章`](demo/看见倒计时的骑手/正文/第004章.md) · [`第005章`](demo/看见倒计时的骑手/正文/第005章.md)
- **追踪台账**：[`伏笔台账.md`](demo/看见倒计时的骑手/追踪/伏笔台账.md) · [`时间线.md`](demo/看见倒计时的骑手/追踪/时间线.md) · [`角色状态.md`](demo/看见倒计时的骑手/追踪/角色状态.md) · [`章节摘要.md`](demo/看见倒计时的骑手/追踪/章节摘要.md) · [`节奏配额.md`](demo/看见倒计时的骑手/追踪/节奏配额.md)
- **去 AI 味对照**：[`demo/deslop-before-after/README.md`](demo/deslop-before-after/README.md)

第 1 章节选：

> “阿姨，把链子摘了，我背您下去。”
>
> “我不去。你们这号人社区讲过，先说人有病，再往外头领。”她攥着衣裳的手没松，“救护车拉一趟多少钱你知道吗？”
>
> “不知道。反正比火化便宜。”

## 双盲评测摘要

在 2026-12-17 的多轮双盲评测中（4 个题面 × 6 个开源小说 skill，共 **24 份盲评样本、17,894 字**），`general-novel-skill` v8.3.0（`6942e19`）综合得分 **8.68**，排名 **第 2**，仅落后 `oh-story-claudecode`（**8.70**）**0.02** 分；其中两个单项排名 **第 1**：

| 指标 | 结果 | 备注 |
|---|---|---|
| 综合均分 | **8.68**（第 2 / 6） | 第 1 为 `oh-story-claudecode`（8.70，差 0.02） |
| 长篇连贯性 | **8.85**（**第 1 / 6**） | 事务化追踪 + 原文摘录核对 |
| 文学去 AI 味 | **8.45**（**第 1 / 6**） | 7 道闸口 + 最小修复，防改过头 |

此后的 **v9.0.0**（`a1928bc`）已落地全部 5 项 P0–P2 评测驱动优化：短语级白名单豁免、起草卡 §6 正反例与按说话轮次分段、竖屏健康对白段长放宽（`--max-avg-para 42`）、同轴留存诊断与四档节奏、题材分阶段切片脚本（`slice_genre_pack.py`）、叙述域抽象词扫描（`--check-abstract-words`）以及卷级快慢节奏配额锁（`anti_resolution_guard.py pacing`）。

> 诚实边界：以上为小样本双盲基线，不替代真实读者留存数据和几十万字连载验证。

## 它解决什么

- **写着写着吃书**：每章是一次事务，正文与章节摘要、角色状态、伏笔台账、时间线、节奏配额一起提交，失败自动回滚；追踪表的每条变更都要附一段能在正文里逐字找到的原文。
- **一股 AI 味，越改越干**：7 道闸口定位套路句式，按“这句有没有用”判断改不改；同时防住改过头的另一种腔调（碎句、一行一段、密集长段、身体反应与紧绷副词套词、叙述者替读者总结）。
- **断更之后接不上**：一条命令说清写到第几章、欠什么账、下一章章纲在不在。
- **大纲被悄悄改写**：章纲不锁定进不了写作流程；锁定后只增不改。

## 短篇创作

除长篇连载外，skill 也写**完整短篇**（4,000–30,000 字），面向知乎盐言、番茄短篇、七猫短篇。短篇走 [`references/workflow/short-story-loop.md`](references/workflow/short-story-loop.md) 的**五段式**（开头钩子 → 铺垫升级 → 矛盾爆发 → 反转 → 结算收尾）：

- **先定情绪再动笔**：意难平 / 甜 / 虐 / 爽 / 恐，情绪与目标平台要匹配（如“虐”配番茄短篇容易投错胎）。
- **人物求立不求全**：每人三个标签（核心欲望 + 行为特征 + 声音特征），不做长篇式小传。
- **结尾句默认交付**：按 [`references/craft/short-story-ending.md`](references/craft/short-story-ending.md) 写点睛句（正文内，≤1 句）/ 彩蛋句 / 碎碎念；用动作收尾，不升华。
- **平台适配按需加载**：字数区间与爽度基调按平台切换，不污染长篇主链。

## 交付与平台发文流程

本仓库内置零依赖 TXT / Markdown 导出 CLI（`scripts/export_book.py` / `novel-cli.py export`；如需 `.epub` 请使用外部工具转换），成稿交付按下列已验证流程完成：

1. **终检与标点规范**：章节正文为干净的 UTF-8 Markdown 文件（`正文/第001章.md`、`第002章.md`……），提交前已做标点归一化、门禁检查与台账核对：
   ```bash
   python scripts/resume.py "demo/看见倒计时的骑手"
   python scripts/check_text.py "demo/看见倒计时的骑手/正文/第005章.md" --gate-report
   python scripts/validate_tracking.py "demo/看见倒计时的骑手"
   python scripts/timeline_manager.py check "demo/看见倒计时的骑手"
   ```
2. **上架物料与封面 brief**：按 [`references/workflow/publishing-pack.md`](references/workflow/publishing-pack.md) 产出书名候选、移动端短简介 / 长简介、标签、卖点、内容警告和封面 brief。**只有在你明确要求实际生成图片且当前会话确有图片工具时**才调用生成工具；否则仅交付结构化 prompt、尺寸与文字安全区，明确说明“未生成图片”。
3. **导出 TXT / Markdown（内置 CLI）**：使用 `scripts/export_book.py`（或 `novel-cli.py export`）将 `正文/` 按自然序（支持卷子目录）合并导出为适合起点 / 番茄 / 知乎盐言粘贴的干净 `.txt` 或 `.md`（默认输出至 `<书名目录>/导出/`）；若需 `.epub`，请使用 Pandoc / Calibre 手动转换：
   ```bash
   python scripts/export_book.py --book "demo/看见倒计时的骑手" --format txt --toc
   python novel-cli.py export --book "demo/看见倒计时的骑手" --format md --toc --chapters 1-3
   ```

## 支持范围

核心只装通用写作工艺（工作流 + 模板 + 禁区清单），题材规则（42 题材 + 九件事正文层规范）与平台规则（长篇番茄/起点/晋江/飞卢 + 短篇知乎盐言/番茄短篇/七猫短篇）做成可插拔参考文件，按需加载。

玄幻、修仙、武道、系统等题材按作品内设定创作与审核，允许复生、瞬移、无代价奖励等超现实机制，不把现实法律或科学作为剧情可行性的门槛。具体见 [虚构世界创作规则](references/craft/fictional-world.md)，6 个补充场景见 [评测集](evals/README.md)。

## 能力证据边界

### 已实现并自动验证

- 轻量意图路由、章意图契约、场景渲染、大纲不足时的 `outline_underfilled` 停止协议，以及正文与追踪的事务边界。
- 本地 Dashboard 的路径隔离、revision 冲突保护、原子保存、备份和可恢复删除。
- 49 个顶层 Python 脚本、132 份 reference（53 份 craft、31 份 workflow、42 张题材卡，含 4 张高频短篇赛道专卡）、29 个 MCP tool；测试收集数（1308）由 `skill.json` 与发布契约核对。平台不支持的符号链接测试可能跳过，运行器分别报告通过、失败与跳过。
- skill 契约、公开版本一致性、工作流闭环和关键文件事务均有确定性校验。
- 限时场景的时间—行动闭环已验证：只使用合法时间来源，整体至少一项时间证据改变后续取舍、分工、顺序、风险判断或验收；主要耗时分支以授权动作中的过程进展、阻力变化或累计身体/环境反馈呈现窗口消耗。

### 有条件能力与降级

- 联网调研与动态平台规则依赖当次可用网络；不可用时必须标记未核验并采用本地资料回退。
- RAG、自定义 Agent 和 MCP 属于可选增强，缺失时保留本地章纲、追踪和机器门禁主链。
- 只有用户明确要求且图片工具可用时才实际生成封面；否则只交付结构化 prompt、尺寸与排版安全区，明确未生成图片。

### 建议性或人工判断

- 文学感染力、平台适配与最终封面文字仍需作者或编辑验收；脚本分数不替代审美与发布审核。
- 自动化校验只证明明确写入契约的行为，不替代真实创作样本的匿名评审与长期连载检验。

## 用法速览

0. **试写**：「先写一章看看」→ `workflow/quick-start.md`（不建工程，标「草稿，未入事务」）。第 1–3 章同时读 `craft/opening.md`。
1. **开书**：「开书：男频玄幻，发番茄」→ `python scripts/init_book.py "{书名}" --genre 玄幻 --platform 番茄` 建骨架，再按 `workflow/book-init.md` 完成定位 / 契约 / 人物 / 敏感词替换表 / 总纲 / 卷纲 / 章纲。
2. **写章**：「写第 37 章」→ 按 `workflow/chapter-loop.md` 走：`resume.py` → `chapter_transaction.py prepare` → 节奏预检与上下文检索 → `drafting-card.md` 起草 → 标点归一化 → 机器闸口与评分 → 更新五表并用 `tracking_delta.py check` 核对原文 → 场景审计 → `validate` → 真实语义自查 → `commit --self-review-confirmed`。
3. **写短篇**：「写一篇番茄短篇」→ `workflow/short-story-loop.md` + `craft/short-story-ending.md`。
4. **拆文 / 扫榜 / 导入旧稿**：分别走 `workflow/deconstruct.md`、`workflow/market-scan.md`、`workflow/import-book.md`。
5. **仓库地图与脚本索引**：[`references/repository-map.md`](references/repository-map.md) · [`references/scripts-index.md`](references/scripts-index.md) · [`SKILL.md`](SKILL.md) · [`references/workflow/session-invariants.md`](references/workflow/session-invariants.md)。

> Windows 提示：若系统里 `python3` 指向微软商店占位 stub（运行无输出），改用 `python` 调用脚本。

## 本地可编辑 Dashboard

```bash
python scripts/dashboard.py "书籍工程目录"
# 或：python novel-cli.py dashboard "书籍工程目录"
```

默认仅绑定 `127.0.0.1`，可查看状态、章节、质量趋势、伏笔台账，并编辑 `.md/.txt/.json/.yaml/.yml/.toml/.ini` 文本文件。每次打开取得 SHA-256 revision，保存 / 删除校验同一 revision（冲突返回 `409 Conflict`），保存前写 `.文件名.dashboard-backup` 并经 `os.replace` 原子替换，删除移入 `追踪/.dashboard-trash/`。

可用 `--host` 显式改为非回环地址，但 Dashboard 没有身份认证或 TLS，只应在可信隔离网络中临时使用。所有页面 / API 检查 Host，POST/DELETE 要求严格同源 Origin 和 `X-Dashboard-Token`；请求体上限 2 MiB，非法 UTF-8 或路径穿越返回 `400/403`。

前端行为测试可用 `node scripts/tests/dashboard_frontend.test.js` 单独运行（Node 18+，无 npm 依赖）；`test_dashboard` 也会自动调用。

## 测试套件（scripts/tests/）

纯标准库 `unittest`，默认 runner 全量运行，收集数由 `skill.json` 与发布契约核对：

```bash
# 运行全部测试
python scripts/tests/run_tests.py

# 运行指定模块
python scripts/tests/run_tests.py test_common test_check_text
```

退出码 `0` 无失败 / `1` 有失败 / `2` 参数错误；skip 不计入实际通过数。

## 编辑团队（assets/agents/）与扩展题材

- **多 Agent 编辑团队**：`assets/agents/` 提供 `planning-editor.md`（策划主编）、`novelist.md`（写作特工）、`anti-ai-editor.md`（反 AI 编辑）、`consistency-reviewer.md`（连载核实官）。日常日更走单 Agent 循环，关键章才启用团队；降级链与返工上限见 [`assets/agents/README.md`](assets/agents/README.md)。
- **扩展新题材**：复制 `references/genres/` 下任一题材卡的栏目骨架（12 个固定栏目 + 九件事正文层规范），撰写新卡并登记进 [`references/genres/INDEX.md`](references/genres/INDEX.md)，核心 skill 不用动。规范见 [`references/genres/GENRE-PROSE-SPEC.md`](references/genres/GENRE-PROSE-SPEC.md)。

## 安装

支持 Claude Code、TRAE、Cursor、OpenCode、Codex、Gemini CLI、Antigravity，以及任何支持 MCP 协议的客户端。

### 方式一：npx 一键安装（推荐）

需要 Node.js 22.20+ 且能访问 GitHub：

```bash
npx skills add xiaoyuCR7/general-novel-skill
```

常用参数：`-g, --global`（全局安装）、`-a, --agent <名>`（如 `claude-code`、`cursor`、`codex`）、`-y, --yes`（跳过确认）、`--list`（仅预览）。示例：

```bash
npx skills add xiaoyuCR7/general-novel-skill -g -a claude-code -y
```

> `npx skills` 会连同 demo/docs 一起装入客户端；介意体积或需离线安装请用下面脚本。

### 方式二：安装脚本（离线 / 精简 / TRAE 等客户端）

仅复制运行必需的 9 项，剔除 demo/docs/缓存。克隆或下载仓库后在仓库根目录执行：

```bash
# Linux/macOS (Bash)
bash install.sh --tool all
```

```powershell
# Windows (PowerShell)
.\install.ps1 -Tool all
```

### 方式三：手动安装

| 平台 | 安装路径 | 命令 |
|---|---|---|
| Claude Code | `~/.claude/skills/` | `cp -R general-novel-skill ~/.claude/skills/` |
| TRAE | `~/.trae/skills/` 或 `.trae/skills/` | `cp -R general-novel-skill ~/.trae/skills/` |
| Cursor | `~/.cursor/skills/` | `cp -R general-novel-skill ~/.cursor/skills/` |
| OpenCode | `~/.opencode/skills/` | `cp -R general-novel-skill ~/.opencode/skills/` |
| Codex | `~/.codex/skills/` | `cp -R general-novel-skill ~/.codex/skills/` |
| Gemini CLI | `~/.gemini/skills/` | `cp -R general-novel-skill ~/.gemini/skills/` |
| Antigravity | `~/.gemini/config/skills/` | `cp -R general-novel-skill ~/.gemini/config/skills/` |

### MCP Server 模式（可选增强）

```bash
cd mcp_server
pip install mcp
python server.py
```

Claude Desktop 配置示例（全部 29 个 `novel_*` 工具见 [`mcp_server/README.md`](mcp_server/README.md)）：

```json
{
  "mcpServers": {
    "general_novel_skill": {
      "command": "python",
      "args": ["/path/to/general-novel-skill/mcp_server/server.py"]
    }
  }
}
```

### Agent 部署（可选增强）

```bash
# Claude Code / OpenCode
cp assets/agents/*.md {书籍工程根}/.claude/agents/

# TRAE
cp assets/agents/*.md {书籍工程根}/.trae/agents/
```

## provenance

- maintainer: Evan A. Xiong
- version: 9.1.0
- created: 2026-07-26
- last_reviewed: 2026-12-19
- review_interval_days: 90
