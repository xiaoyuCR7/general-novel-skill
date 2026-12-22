# CHANGELOG

## v9.5.0 (2026-12-22)

- **UTF-8 编码与错误卫生（PR #18）**：补齐全部 72 处显式 `encoding="utf-8"` 调用，修复 `scripts/llm_writer.py` 静默异常吞没与错误响应解码，新增 AST 回归测试 `test_encoding_hygiene.py`（维护者：`Evan A. Xiong`）。
- **打包器精简与规则去重（PR #19）**：`scripts/skill_packager.py` 排除 `scripts/tests/`、`__pycache__/`、`*.pyc` 与 `.pytest_cache/`；合并 `hooks.py` 与 `text_checks/rules.py` 的 5 个重叠规则 ID（单一事实来源）；修复 `scanners.py` 同行多命中检测（`pat.search` → `pat.finditer`），新增回归测试 `test_rule_dedup_and_multihit.py`。
- **文本检查精度与中英混用引号检测（PR #20）**：细化 `no-only`（「没有 X，只有 Y」）严重度判定（抽象情绪对比保持 `blocking`，具象事实/感官对比降级为 `advisory`），升级 `gate_repair.py` 修复提示，新增中文正文英文直引号混用检测规则与 `test_check_text_precision.py`。
- **长篇开篇钩子密度增强（PR #21）**：强化 `references/craft/genre-formulas.md` 及都市/悬疑/仙侠/科幻核心题材卡前 300 字商业钩子模板（「反常事件 + 即时损失/悬念 + 具象道具落点」），增强 `quality_score.py` 开篇冲突密度检测并新增 `test_opening_hook_density.py`。
- **超大脚本模块化拆分（PR #22）**：将 `anti_resolution_guard.py`、`quality_score.py`、`story_graph.py` 拆分为内聚子包（单文件均 ≤ 25 KB）与薄 CLI 入口，保持 100% 向后兼容并同步 `skill_packager.py`。
- **插件清单与零依赖 DOCX/EPUB 导出（PR #23）**：新增 `.claude-plugin/plugin.json` 与 `.clawhub/manifest.json`，`skill_packager.py` 打包 Claude 插件时包含 `.claude-plugin/`；`scripts/export_book.py` 新增纯标准库 `.docx`（OOXML）与 `.epub`（EPUB 3.0）导出格式及单元测试，同步 `tests_count` 至 `1312`。
- **发布元数据同步（PR #24）**：统一 `config.py`、`skill.json`、`SKILL.md`、`README.md`、`README_EN.md`、`novel-cli.py`、`.claude-plugin/plugin.json`、`.clawhub/manifest.json`、`CHANGELOG.md` 与 `test_release_contract.py` 至 `v9.5.0`。

## v9.1.0 (2026-12-18)

- **核心大脚本模块化拆分（阶段 2，#10 / #12 / #13 / #14 / #15）**：将 4 个超大单体脚本全部拆分为薄 CLI 入口 + 内聚子包（单文件均 ≤ 35 KB），保持 CLI 参数、stdout/stderr、退出码与 Python 导入完全向后兼容：
  - `scripts/content_expander.py` → `scripts/content_expander_pkg/`（PR #10）
  - `scripts/beat_sheet_generator.py` → `scripts/beat_sheet_pkg/`（PR #12）
  - `scripts/context_manager.py` → `scripts/context_pkg/`（PR #13）
  - `scripts/novel_flow.py` → `scripts/novel_flow_pkg/`（PR #15）
  - 同步 `scripts/skill_packager.py` 以打包 `beat_sheet_pkg/`，新增 `rhythm_engine` 打包回归测试并将 `skill.json` `metadata.tests_count` 更新至 `1292`（PR #14）
- **打包器文本校验与健壮性修复（阶段 1，#9 / #11）**：
  - 修复打包器文本检查逻辑并补充测试（PR #9）
  - 清理 P1 健壮性问题：补充损坏门禁历史 JSON 的 stderr 警告处理，合并后 `skill.json` `metadata.tests_count` 对齐至 `1290`（PR #11，替代 PR #8）
- **发布元数据同步**：统一 `config.py`、`skill.json`、`SKILL.md`、`README.md`、`README_EN.md`、`novel-cli.py`、`CHANGELOG.md` 与 `test_release_contract.py` 至 `v9.1.0`（维护者：`Evan A. Xiong`），更新 README/README_EN 测试徽章至 `1292`。

## v9.0.0 (2026-12-17)

- **白名单按字符偏移精准豁免（P0）**：`scripts/check_text.py` 新增 `_whitelisted_spans` / `find_non_whitelisted_spans`，重构 `is_whitelisted` 与 `scan_lines`；同行同时出现白名单复合短语与真实禁用词时不再整行盲豁免。
- **起草卡对比句式与短篇拆段指引（P0）**：`references/craft/drafting-card.md` §6 补充「不是A，而是B」「一丝」及高压动作副词反→正替换对照，并明确短篇会议/取证对白按轮次拆段。
- **竖屏短对白均段长告警校准（P1）**：`scripts/check_text.py` 对 24–42 字健康区间内含对白的短节奏段豁免 `degradation-paragraph`（`<5` 连排）与 `ai-para-rhythm-uniform` 误报；`short-story-loop.md` 与 `corpus-baseline.md` 统一固化 `--max-avg-para 42 --plain-text`。
- **三层同轴诊断与四档详略体检（P1）**：`outline-system.md` 与 `quality-checklist.md` 新增「中期目标 × 认同感 × 同维度上位补偿」诊断及四档详略 /「删过程留结果」反向体检。
- **题材卡分阶段切片、抽象词扫描与卷级节奏锁（P2）**：新增 `scripts/slice_genre_pack.py` 支持 `plan`/`write`/`all` 切片；`check_text.py` 新增 `scan_abstract_words` 与 `--check-abstract-words`（对话域豁免）；`anti_resolution_guard.py` 新增 `check_volume_pacing_quota` 与 `pacing` 子命令。

## v8.3.0 (2026-12-17)

- **MCP Server（#1）**：修复 stdio 模式 stdout 污染、HTTP 传输方式与端口绑定，修正 14 个现有 tool 的 CLI 参数拼接并补齐 `novel_chapter_transaction`、`novel_tracking_delta`、`novel_timeline_manager`、`novel_author_preferences`、`novel_source_materialize` 共 29 个工具。
- **跨平台安装脚本（#2）**：修复 `install.ps1` `Test-Path` 语法、失败退出码判定与 Antigravity 路径；修复 `install.sh` `set -e` 下算术表达式零值退出、Bash 3.2 空数组展开与 `-t` 缺参问题。
- **Windows / OneDrive 与并发锁（#3）**：`is_link_or_junction()` 放行 OneDrive 云文件重解析标签并拦截真实 symlink/junction；`novel_flow.py` 在 Windows 下改用 Win32 `ctypes` 检测 PID 存活；多脚本统一 UTF-8 stdio。
- **工艺规则与脚本自洽（#4 / #7 / #8）**：清理工艺文档自相矛盾与 AI 腔示例，纠正 `anti_resolution_guard.py` 钩子词表与 `check_text.py` 单换行分段、`is_whitelisted` 旁路、去重正则与内置白名单；将 `chapter-loop.md` 交付前场景审计移至 Step 7 提交之前，解耦 `SKILL.md` 起草阅读；将全部孤儿工艺文件接入按需路由，新增 `vip-launch-and-retention.md` 与 `audio-and-panel-format.md`。
- **Dashboard 安全与事务（#5）**：修复前端所有动态 HTML 插值的 XSS 转义；修复文件树 `.as_posix()` 路径分隔符；服务端保存与删除接入 `chapter_transaction.transaction_lock` 及 pending 事务防绕过检查。
- **打包器、核心脚本与 Agent 模型解耦（#6 / #11 / #13）**：`skill_packager.py` 同步真实 `MICRO_SKILLS` 清单并打包 `references/` 与 `assets/`；修复 `author_preferences.py` 死 PID 锁自动恢复、`quality_score.py` `utf-8-sig` 与成对引号提取、`novel-cli.py` 子命令参数转发、`llm_writer.py` 句柄泄漏与 Anthropic 协议适配；移除 `assets/agents/` 中的虚构模型 ID 改为通用分层标签（T0/T1/T2）。
- **题材卡与平台文档（#10 / #14）**：补充 19 张偏薄题材卡正文层规范，新增 `wuxia.md`、`qingxiaoshuo-erciyuan.md`、`guize-guaitan.md`、`jiazu-goudao.md`（合计 38 张题材卡），修正都市/平台基线与短篇导语字数范围。
- **示例库与演示对照（#9）**：修复《看见倒计时的骑手》第1–5章段间空行与单换行密集段落、第1章开篇压力钩子与第15段实测微试验、第2/3/5章时间线算术、文风锚实测基线并重建门禁与实体索引；同步刷新 `demo/deslop-before-after/` 对照数据。
- **文档契约与 CI（#12 / #13）**：同步 `README.md`、`README_EN.md`、`commands.md`、`session-invariants.md`、`scripts-index.md`、`repository-map.md`、`skill.json` 至 `v8.3.0`；将 `README_EN.md` 与 `mcp_server/README.md` 纳入 `skill_contract.py` 审计；收紧 CI 与跨平台冒烟工作流真实失败判定。

### 2026-11-16

- 第二轮盲评后的正文规则：续写停在发现上时执行「发现即收」，发现之后不写整理段；续写从阻力起手。排除、不在场和能力限制按 `character-consistency.md` 的「排除要闭合」，用一个读者能核对的差异把缝堵上，个数和时长要能重算。开篇补「首句钩子与可测的能力」，金手指第一次出场要有一次能算出结果的小试验，中段不插多年回顾。说书预告（很多年后 / 后来才明白）、空转对照句和含混痕迹写入写时预防；兑现仍指回前文那一件，不靠热搜、来电或新冒出来的信封。章尾钩子、开篇硬目标和低 AI 腔的原规则保留。
- 开篇：第 1–3 章（含无工程试写）必须读 `opening.md`。新增硬目标：约 300 字内主角进入正在发生的压力，约 1000 字内出现挂在动作或物件上的异常，前三章至少一次当面冲突；番茄/飞卢/起点/晋江只决定这三条有多靠前。附正例与反例。
- 连载章尾：`scene-rendering.md` 要求 serial 章停在能引出问题的威胁、抉择或物证上，招式直接用 `hooks.md` 的章尾 13 式。closed/finale 仍不造钩子。预告句、景物留白和「才刚刚开始」仍然禁止。
- 入口：`SKILL.md` 改为路由，共同不变量移到 `workflow/session-invariants.md`。README 开头增加五分钟上手；目录树、能力对照和脚本说明分别移到 `references/repository-map.md` 与 `references/scripts-index.md`，正文未删。

### 2026-10-12

- `SKILL.md` 新增短篇一节：短篇不建追踪五表、不走章事务与 `resume.py`，以小节大纲为授权，并写明门禁与停止点。导入旧稿的长短篇判定统一按总字数（< 3 万字为短篇），`import-book.md` 不再按单章均长判断。
- `SKILL.md` 的触发描述改为中文，补齐短篇、导入旧稿、拆文仿写、扫榜等场景；`skill_contract.py` 接受以「用于」开头的中文描述。
- 书籍之上的目录带链接时不再误报：`context_manager.py` 与 `resume.py` 只检查书籍目录本身及其内部，不再检查它之上的各级目录（macOS 的 `/tmp`、`/var`，搬到别的盘的文件夹）；书籍目录本身是链接时仍拒绝，并给出应改传的真实目录。`source_materialize.py` 保持拒绝上级链接，拒绝信息里附解析后的路径。
- CI：Python 3.8/3.9 的任务固定到 `ubuntu-24.04`（`ubuntu-latest` 迁到 Ubuntu 26 后没有这两个版本的构建）；矩阵加入 3.13、3.14；Actions 升到 Node 24 版本。
- 移除 `.claude-plugin/` 与 `commands/`（安装介绍已删除，不再维护插件分发）。
- `ranking_crawler.py`：已缓存的完整榜单可直接回答 top N 请求，不再重复抓取；其单元测试禁止访问真实网络（此前 6 个对比用例因缓存键不一致每次都会真的请求三个站点，本机全套测试因此要 7–12 分钟，现约 80 秒）。
- CI 修复：MCP 测试在未安装可选依赖时跳过而不是导入失败；测试运行器把临时目录解析为真实路径（Windows 短路径、macOS `/var` 链接）；工作流统一 UTF-8 并移除已下线的 runner 镜像。
- 时间线按行加载：写章上下文只取时间锚点、最近 10 章、约定列未了结的行和章纲以「第N章」点名的旧行，活跃部分不再随章数增长；新增 `timeline_manager.py archive` 生成卷末归档候选（只读，未了结的约定保留为硬约束并列出待作者确认）。
- `rhythm_guard.py --plan-dir`：按章号顺序预检一批未写章纲的节奏声明，交付前发现彼此的冷却冲突；已写入章纲的批次衔接复核。
- 时间线检查：同一天内写明不同钟点的章节不再被提示为分支冲突。
- 起草按情节点对账的指引；字数不足时门禁给出差额与补法；单 Agent 自查增加跨章物件归属、在场才知道的细节、跨章重复句式三项。
- 示例书经一次独立审稿后逐章修订（1 处硬伤、11 处应改），审稿发现与处理写入 `demo/README.md`。
- 示例书《看见倒计时的骑手》续写到第 5 章（共 11538 字），第 3–5 章章纲锁定并补「实际执行」批注；示例说明移到 `demo/README.md`，避免书籍根目录的说明文件被恢复脚本判为未识别稿件。
- README 开头改为定位、上手与成稿展示；新增英文说明 `README_EN.md`。
- 示例书换为按完整流程写成的《看见倒计时的骑手》（2 章，含章纲、设定与五张追踪表）；移除旧示例。
- Dashboard 修正：最新章节只算已写正文、章节标题取自正文首行、字数不含标题行、伏笔台账按四节解析并显示条数。
- 匿名盲评第二轮的修正：`verify` 对被拒绝的上下文包报 `not_ready` 及原因；单 Agent 时的冷读自查；决定性选择须由主角做出、章尾落到可行动的东西上。
- 匿名盲评测试后的修正（测试材料不随仓库发布）：
  - 新增 advisory：叙述者点评成片（`narrator-gloss-tic`）、一行一段占比过高（`one-line-paragraph-tic`）；短对白与读数不误报。
  - 写时预防补充：演完不点评、段落写实、用到之前先出现、人物有分量；并在 `scene-rendering.md` 内列出机器禁词与禁用句式，起草时不必读脚本源码。
  - `opening.md` 补第一章四件事：既有压力参与选择、给出向前的目标、卖点兑现或承诺、对手戏人物有自己的打算；章名不说破反转。
  - 章纲模板新增「状态」行；未锁定的章纲 `prepare` 以 `outline_unlocked` 拒绝，作者明确授权时用 `--allow-unlocked-outline`。
  - `context_manager.py` 解析「出场人物」时去掉括注，括注声明不在场（电话、微信、回忆等）的人不再强制要求人物卡。
  - `check_text.py` 字数按正文计，不含章节标题行。
  - 明确修复轮数口径（非阻断改动不单独计轮，blocking 清零后只集中处理一次）与 A 配额/档位的搭配。
- 新增轻量模式 `workflow/quick-start.md`：无书籍工程时五个问题 → 迷你章纲 → 草稿 → 一次机器自检，交付标「草稿，未入事务」；已有工程不得借此绕过章事务。
- 新增 `scripts/tracking_delta.py` 与 `assets/templates/tracking-delta.json`：追踪变更逐条附正文摘录，机器核对摘录逐字存在、关键实体出现、伏笔 ID 已登记，并由同一份增量生成/替换章节摘要条目。只证明有出处，不替代语义自查。
- 去 AI 味：明确只对读感负责、不承诺检测器分数；生成退化段改为重写而非修补。新增 `demo/deslop-before-after/` 可复现对照。
- Agent 推荐模型更新为当前 Claude 5 系列 ID。

### 2026-10-11

- 去 AI 味检测减少 blocking 误报：反序对比不再把「可是/只是/总是/还是」当判断词，也排除「不是吗」「不是…就是…」；否定排比不再命中「无奈/无数」等复合词和带「也」的普通并列；「一丝不苟」等成语豁免；「钩子/铺垫」只在写作术语语境下判工程词泄漏。
- 弯引号 `“”` 识别为对话域（此前只认直引号与「」），对白内禁用词恢复为 advisory。
- 新增密度型 advisory：无「而」的否定对比成片（`bare-contrast-tic`）、身体反应套词（`body-cliche-tic`）；对话标签检测改为只看公式化修饰标签，普通「说」不计，并修复原检测基本不触发的问题。
- AI 味分数不再重复计入 Gate C；工程词泄漏单独标为 `ai-meta-leak`，不再混入解释腔。
- `deslop-engineering.md` 重写为执行顺序与安全边界，服从 `anti-ai-style.md`：去掉强制条数、一律外化、正文内标记、独立轮数等冲突规则，修正删改比例口径，替换本身带电报体/留白模板的「自然文本」示例，新增「改过头的信号」。
- 反 AI 编辑的 Gate 说明改为按功能判断；写作特工与场景渲染新增「写时预防套路腔」。

### 2026-09-10

- 虚构题材的可行性以作者授权和作品内规则为准，复生、瞬移、武道奇观、系统奖励不要求现实科学或法律依据；核实官按正文与世界规则双向证据判断。
- 区分自由设定提案与锁定事件续写；无敌、无限资源、无代价路线不强加冷却或惩罚，仍保留本书能力条件和因果一致性。
- 修仙与玄幻脑洞卡改为条件化建议，系统/面板/数据不再自动写入硬禁词；武道按背景分流，系统机制不自动归为快穿。
- 时间线支持明确标记的闪回、插叙、时间回溯、时间循环和重生，改为语义复核提示；未标记倒退仍报错。
- 新增6个虚构世界评测输入及 `skill_eval.py --suite` 选择能力，保留默认24例；用例准备不表示模型已通过。

### 2026-09-05

- 将质量分数、等级及兼容 passed 字段明确为启发式统计；机器门禁与语义审核分别标为未运行，旧报告与趋势同样遵守边界。
- 图谱自动关系增加断言类型、语境、来源片段/哈希与未确认状态；修订替换同源旧证据，提供按章节的只读影响清单。
- 上下文保留未知追踪分区，记录选择/省略理由；旧格式仅生成工程外整理候选，不自动更改追踪。
- 新增显式作者偏好 CLI，支持范围查询、修订冲突、撤回与证据历史；不自动推断或保存用户偏好。
- 新增24个 Agent 场景及12题合成 BM25 夹具，分开记录准备、实际工件和语义评阅；不将脚本测试当作文学质量证据。
- 将专项场景规则与示例改为条件加载，保留通用授权、因果及事务不变量。
- 修复 MCP 统计趋势参数适配，并允许图谱影响工具按章查询。公开版本保持 v8.2.0，待正式发布再统一升级。

## v8.2.0 (2026-08-31)

- 限时行动只采用输入或上下文已有的合法时间来源；整体至少一项时间证据必须改变后续决定，不设固定报时频率。
- 保护下游汇合屏障：各前置分支完成前不得提前产生汇合后的效果；仅在输入明确要求多人共同或同时操作时，才要求所有参与者就位后从动作起点共同开始。
- 主要串行或并行分支不得只写开始与结果；须用授权动作中的中间进展、阻力变化或累计身体/环境反馈中的至少一项呈现窗口消耗。
- 跨阶段倒计时仅在后续读数确实改变行动范围、风险判断或验收取舍时，于实际决策点出现；只报告进度的读数应删除或改成非时间证据。
- `minimal_fix` 仅可复用既有合法时间来源，不新增工具、不改动无关动作；其他缺陷按各自类别做最小修复。
- 上述契约已贯穿小说家、连载核实官、章节循环与编辑团队工作流。
- 确定性契约测试完成闭环，并通过密封盲测门禁：候选方案获得 6/8 票，P0 为 0，评分与长度门槛全部通过。

---

## v8.1.0 (2026-08-30)

- 新增 `on_page_requirements` 的正文显式约束与四项共享场景审计：正文证据、转折桥、倒计时行动预算、道具交接归属。
- 关系解释删除保留必要状态信息，避免为去冗余而破坏读者可读性。
- `repair_round` 由持久返工轮次映射并贯穿恢复调用，封闭两轮修复上限。

---

## v8.0.0 (2026-08-27)

### 契约与旧工程兼容修复

- 事件规范名、旧别名与精确归一化收敛到 config；记录输出可被追踪校验器接受。未知事件/冲突声明明确失败，拒绝前缀猜测；既有事件和配额冷却不变。
- 人物列表去除句末标点和明确的“无新增人物”说明；缺独立人物卡但有明确本人状态的旧工程可生成带来源提示的 state-only 上下文。空卡、不可读卡、缺状态仍阻断，后续补卡令旧包过期。
- 在章节事务流程中记录备份成功后、编辑前的目标状态，并保护 LF/CRLF 原稿字节及操作先后顺序。
- 修复正常中文闭引号章尾被误报截断的 advisory；保留真实无终止标点的提示，不改门禁级别或阈值。

### 轻入口与写作质量内核

- 将 `SKILL.md` 收敛为按意图加载 reference 的轻量路由器，明确作者决定、正文、追踪、大纲与设定的权威顺序。
- 新增章意图契约、场景单元渲染规则与 `outline_underfilled`/`missing_beat_budget` 停止协议，阻止机械扩纲和无授权注水。
- 新增低连接密度检测与日更 fail-fast 集成，保留必要指代、因果连接、伏笔和自然句群。
- 补强情绪兑现前后行为对照、按回合新作用取舍重复动作、去套话保留互动反应，以及首批/滚动/改纲后的跨章时间与主张衔接复核；不新增剧情授权或机械情绪配额。

### 安全编辑与发布物料

- Dashboard 增加路径隔离、SHA-256 revision 冲突检测、原子保存、同目录备份与可恢复删除；外部改动时返回 `409 Conflict`。
- 新增简介、标签、卖点、内容警告和封面 brief 工作流；图片生成严格区分工具可用/不可用，并验证标题与作者文字。

### 工程与验证

- 默认 runner 纳入事务、Dashboard、契约、恢复、风格豁免与工作流闭环回归；测试收集数由 `skill.json` 与发布契约核对。
- skill 契约、公开版本同步、完整测试和多版本语法检查进入 CI/发布流水线。

---

## v7.0.0 (2026-08-14)

### 工程修复（三方对比审计落地）

- **Windows GBK 编码**：13 个脚本补 `sys.stdout.reconfigure(utf-8)`（原 6 脚本在中文 Windows 控制台 emoji 崩溃）；`novel_flow.run_script` 子进程捕获加 `encoding="utf-8"`。
- **MCP Server 修复**：24 个 tool 原以 `main(args)` 调零参 `main()` 全抛 TypeError，改为统一 `_run_script` 子进程分发；安装纳入 mcp_server + `requirements.txt`。
- **配置单一来源**：字数阈值/超时/事件冷却收敛到 `config.py`（新增 `EVENT_META`）；`editorial_manager`/`novel_flow` 硬编码阈值改为 import config。
- **事件冷却正确性**：删除 `rhythm_guard` 里数值矛盾的 legacy 表 + 重复检查，统一走 `config.EVENT_META`（bond=3/revelation=5，与 event_matrix 一致）。
- **中文分词修复**：`tokenize_chinese` bigram 改为在过滤后 chars 上滑窗，消除空白/标点混入。
- **机械 Hook 部署**：新增 `hook_entry.py`（Claude Code 事件分发器，fail-open + `<!-- lns:skip -->` 豁免）+ `deploy_hooks.py`（settings.json 幂等注册/卸载）。
- **回滚 v6.3 未完成合并**：删除 `retrieval.py`/`event_system.py`（未接线、未测试、非干净超集），`entity_index`/`rag_retriever`/`rhythm_guard`/`event_matrix` 恢复 canonical；novel-cli 命令表同步。
- **测试全接通**：`run_tests.py` 从 10 模块扩到 20 模块，744 测试全量运行（原默认仅 189）。

### 章节时间线管理模块（新增功能）

- **新增 `timeline_manager.py`**：把「Agent 手写 时间线.md」升级为完整时间线系统——
  - 解析兼容模板表格式与旧 `### 9月3日——第N章` 格式，产出机器可读 `追踪/timeline.json`。
  - 时间归一化支持公历/自定义纪元/相对天数/时间锚点引用（`@A1±偏移`）。
  - **五类冲突检测**：C1 时间倒退（ERROR）/ C2 静默跳跃过大（WARN）/ C3 承诺到期未兑现（WARN）/
    C4 前文引用矛盾（WARN）/ C5 分支时间交错（WARN），中文数字（七日后）也识别。
  - **可视化**：mermaid timeline + ASCII 表 + 自包含 HTML 时间轴（`timeline_chart.html`）。
  - **时间锚点**：md 顶部「## 时间锚点」区块声明绝对时间参照，章节 `@A1+3` 引用。
- **集成**：`novel_flow.py check` 增 timeline_check 步骤；`novel-cli.py timeline` 命令；`config.py` 增
  `TIMELINE_JSON_FILE`/`TIMELINE_MAX_SILENT_GAP`/`TIMELINE_CHECK_ENABLED`。
- **测试**：新增 `test_timeline_manager.py` 17 例（parse 两格式/normalize/锚点/C1-C5/viz），全量 761 测试通过。

---

## v6.8.0 (2026-08-10)

### 章节衔接工艺（新增功能，章间无缝连接）
把「上一章结尾 + 下一章开头」当作一个独立设计单位（**咬合面**），系统化消除章间割裂感：

- 新增 `craft/chapter-junction.md`：章间因果链（直接/延迟/并列三型 + 因果链三问 + 前情触发补环）、
  四类过渡元素（悬念延续 / 线索承接 / 场景自然转换 / 情绪过渡）、章间四拍对位（章 N 钩子 =
  章 N+1 承接的引信；结算残账做天然衔接）、动机连贯（第一动作定律 / 动机断点检测）、
  呼应前文与预示后续（章首回声 / 细节回扣密度）、割裂感五病诊断（重新定位 / 时间线断裂 /
  情绪断崖 / 因果缺环 / 动机突转）+ 衔接自检 9 条。
- `workflow/chapter-loop.md`：Step 4 结构四拍挂接衔接工艺；Step 6 检查清单新增章间衔接项
  （15-19：钩子兑现时效 / 线索簿三查与场景转换三问 / 情绪过渡 / 动机链 / 呼应预示）；
  Step 7 章节摘要「承上/启下」两栏改为**必填**（衔接设计记录 + 断更恢复依据）。
- `craft/hooks.md`：章首纪律挂接衔接工艺（钩子招式库 ↔ 咬合面方法论）。
- `craft/chapter-meta.md`：causal_chain 的 `from_previous`/`to_next` 挂接衔接工艺，与摘要「承上/启下」一致。
- SKILL.md 文件地图新增「章间衔接」行，能力清单同步。
- 版本号统一升级至 6.8.0。

### 测试
- 仅文档工艺新增 + 流程集成，无脚本改动；version_sync 四文件版本一致。

---

## v6.7.0 (2026-08-09)

### 长篇单章字数联网核验修正（数据校正）
联网核验 2025-2026 主流平台单章字数现实，修正 skill 内陈旧/不合理的单章字数约束：

- `craft/corpus-baseline.md`：**起点中文网单章 3000-4000 字 → 2000-3000 字**（签约下限 2000、平均约 2500，原数据偏长）；同步修正 check_text 门禁示例、档位表、爽点密度引用、快速对照表（起点 2000-3000 ±200，警告 <1800 或 >3200）。新增飞卢行（上架前 1500-2000 / 上架后 2000-5000）。
- `workflow/book-scaling.md`：单章字数范围 **2500-4500 → 2000-4500**（默认 3000 不变），并修正规模参数互锁（每卷章数 60→100、总卷数 8→10、总章数 800→1000，满足「每卷字数 = 每卷章数 × 单章字数」）。
- `platforms/platform-guide.md`：番茄单章 2000-3000 → 2000-2500，起点 2000-4000 → 2000-3000（大章 4000）；新增飞卢平台要点（快更、分阶段章长）。
- `craft/commercial-core.md`：平台适配表章长列同步。
- `scripts/config.py`：短篇默认区间 3000-15000 → **4000-30000**，与 v6.5 文档闸口对齐（原为过时遗留值）。
- 机器闸口 `hooks.py` / `novel_flow.py` 单章下限 2000 维持不变（与各平台签约/推荐下限一致）。

### 测试
- 实际运行 189/189 通过

---

## v6.6.0 (2026-08-08)

### 敏感词替换表（新增功能，长篇开书必建）
长篇开书流程新增敏感词处理文档：正文写作前（世界观/人物卡建立后）建 `设定/敏感词替换表.md`，
把真实地名/机构/人物/事件 → 全书统一虚构代称。三件套：**地名代称系统**（真实地名→代称一行一映射）、
**别称置换规则**（机构/职务/群体→固定置换词）、**地名脱敏处理方法**（模糊化/架空化/时间脱敏）。

- 新增 `templates/sensitive-word-replacement.md`：每书一张表的母版（五节：地名代称/别称置换/脱敏处理/题材敏感点/平台红线备忘）
- 新增 `craft/sensitive-word-replacement.md`：方法论（八条造代称纪律 + 写作期执行 + 机器核对 + 与禁用词.txt 分工）
- `init_book.py` 开书自动拷贝骨架表；`book-init.md` Step 2 与世界观同步建表；`chapter-loop.md` 写前检索 + 写中约束 + 自查清单第 14 项
- 必禁真实专名并入 `设定/禁用词.txt` 可由 `check_text.py` 机器拦截（与去 AI 腔禁用词分开管理）
- 涉及文件：`SKILL.md`、`README.md`、`skill.json`、`scripts/init_book.py`、`scripts/config.py`、`assets/templates/book-structure.md`、`workflow/book-init.md`、`workflow/chapter-loop.md`、`workflow/commands.md`
- Demo 项目补 `设定/敏感词替换表.md` 实测样例
- 版本号统一升级至 6.6.0

### 测试
- 189/189 测试通过

---

## v6.5.0 (2026-08-08)

### 短篇字数区间检查（新增功能）
联网核验 2025-2026 平台投稿现状，修正三平台短篇字数约束（旧数据已过时）：

| 平台 | 旧值 | 新值（联网核验） |
|---|---|---|
| 知乎盐言 | 1–3 万字 | 8000 字起投，1–2 万字最佳 |
| 番茄短篇 | 3000–1 万字 | 6000 字起（签约门槛），1–3 万字，1.5 万–3 万最易过签 |
| 七猫短篇 | 5000–2 万字 | 4000 字起（后台满 4000 可签），投稿 1–3 万字 |

- 通用短篇区间：5000–20000 → **4000–30000 字**；`short-story-loop.md` Step 6 闸口命令同步（`--min-chars 4000 --max-chars 30000`）
- Step 6 精修新增第 3 项检查：「字数是否在目标平台范围内」，超出区间按五段式比例删
- 涉及文件：`workflow/short-story-loop.md`、`platforms/platform-guide.md`、`platforms/short-submission.md`、`workflow/commands.md`
- 版本号统一升级至 6.5.0

### 测试
- 189/189 测试通过

---

## v6.4.0 (2026-08-03)

### 短篇结尾句工艺（新增功能）
- 新增 `craft/short-story-ending.md`：三类结尾句创作方法论——点睛句（正文最后一行，情绪最后一击）、彩蛋句（正文外一句隐藏信息）、碎碎念（作者文后话）
- **结尾句为短篇默认必加步骤**，且要求简短：点睛句 ≤1 句（30 字内）、彩蛋句 1 句、碎碎念默认 1 句最多 2 句
- `short-story-loop.md` 新增 Step 7（默认必做），与「结尾不升华」铁律协调（点睛句不是总结句）
- `commands.md` 新增「写短篇」「结尾句」命令入口
- SKILL.md/skill.json 触发词补充：结尾句/点睛句/彩蛋/碎碎念
- 版本号统一升级至 6.4.0

### 测试
- 189/189 测试通过

---

## v6.3.0 (2026-07-30)

### 架构优化
- **统一检索系统**：合并 `entity_index.py` + `rag_retriever.py` → `retrieval.py`，消除 ~400 行重复 BM25 代码，统一索引文件
- **统一事件系统**：合并 `rhythm_guard.py` + `event_matrix.py` → `event_system.py`，事件类型+冷却值单一定义，消除两处硬编码
- **版本号统一**：skill.json/SKILL.md/README.md/config.py 全部同步至 6.3.0
- **AI 阈值修复**：check_text.py 从 config.py 导入 `AI_SCORE_THRESHOLDS`，消除硬编码不同步 bug
- **CLI 增强**：novel-cli.py 新增 10 个子命令（prepare/track/daily/report/revise/rollback/unlock/snapshots/retrieval/event）
- **version_sync.py**：CI 用版本号一致性检查
- **.gitignore**：排除 `__pycache__/`, `*.pyc`

### 消除冗余
- 脚本数：33→31（合并 4→2，增 1）
- MCP tool 预计：26→24
- 删除 `mcp_server/__pycache__/` 已提交产物

### 测试
- 189/189 测试通过，耗时 1.0s

---

## v6.2.0 (2026-07-30)
- 章节入口模式与人格推荐器（8 种入口 + 3 种人格）
- check_text.py v3.2：20 种 AI 写作模式检测
- anti_resolution_guard.py：6 种速决模式 + 冷却期
- content_expander.py v2.0：8 策略扩充
- ranking_crawler.py：3 平台 9 榜单爬虫
- CI/CD 自动化流水线（3 个 GitHub Actions）
- 真实 Demo 项目（5 章完整样例）
- 测试：CI 默认 189 例（10 核心脚本，5 Python 版本 × 3 平台验证），全量 744 例（20 脚本模块）

## v6.1.0 (2026-07-29)
- 跨平台支持：MCP Server 26 Tools、install.sh/install.ps1
- 工程增强：config.py 环境变量覆盖、novel_flow.py 幂等回滚
- 质量保障：static_check.py、benchmark.py、check_text.py v3.1
- 知识图谱：story_graph.py extract 命令
- 测试：109→189 例
