# Cosmos 相对原生 `pstack` 的改动说明与待实测清单

本文档记录 `cosmos` 仓库基于上游 `cursor/plugins/pstack`（v0.15.51，基线提交 `39680ff`）所做的精确裁剪、重命名、六工具（Codex / Claude Code / ZCode / Cindy / Deepseek Harness / AGY）适配，以及已落地的实测演进与后续待验证事项（已同步至提交 `7d277d1`，当前共计 **35 skills + 2 agents + 23 playbooks**）。

---

## 一、相对原生 `pstack` 的具体改动

### 1. 已删除的 Cursor 专属与冗余文件

| 原生路径 | 体积 / 文件数 | 删除原因 |
| --- | --- | --- |
| `.cursor-plugin/plugin.json` | 1 文件 (722 B) | Cursor Marketplace 专属清单；保留根 `plugin.json` 并改为 `cosmos` 通用清单 |
| `automations/benny/` | 12 文件 (~69 KB) | 依赖 Cursor Slack Automations 平台，其余 6 个工具均无该运行时 |
| `skills/make-bot-ui/` | 1 文件 (~4.6 KB) | 依赖 Cursor webhook (`api2.cursor.sh/automations/webhook/...`) 与 Grok Bot、`SendToUser` |
| `skills/ketchup-video/` | 1 文件 (~3.9 KB) | 重型视频/多帧渲染与校验流程，token 与媒体构建成本极高且非日常必需 |
| `skills/cosmos-mode/references/bugbot-triage.md`（原 `skills/poteto-mode/references/bugbot-triage.md`） | 1 文件 (~9.6 KB) | 专用于 Cursor Bugbot review threads，已无 Bugbot 环境 |
| `docs/guide/images/` | 6 张 JPEG (~2.32 MB) | 指南插图纯二进制体积，非 agent 必需 |
| `assets/logo.png` | 1 文件 (~361 KB) | Cursor 插件市场展示图 |
| `skills/in-your-own-words/` | 1 文件 (225 B) | 单句“先用自己的话复述”规则直接并入极简全局规则 [`rules/AGENTS.md`](../rules/AGENTS.md)，消除独立 skill 启动开销 |
| `skills/principle-*/` | 24 目录 (24 文件) | 经实验 1 盲评消融（[`docs/ablation-eval-1.md`](./ablation-eval-1.md)）证实独立 leaf 与强制读全文带来 `+0.00` 中位数增益且 20/24 从未打开，按预注册规则裁减；保留 `cosmos-mode` 内联原则索引（57 → 33 skills，后新增 `/pr` 与 `/prd` 至 **35 skills**） |

注：`skills/statechart/scripts/test/`（~4.1 MB Lean/TLA+ 回归语料）保留在仓库中供 `/statechart` 自测使用，但因安装脚本采用 symlink（Unix）与 junction（Windows），不占额外拷贝体积，也不会注入会话上下文。

### 2. 重命名与路径收敛

| 原生 `pstack` 名称/路径 | `cosmos` 新名称/路径 | 说明 |
| --- | --- | --- |
| `skills/poteto-mode/` | `skills/cosmos-mode/` | 主调度器改名 `/cosmos-mode` |
| `agents/poteto-agent.md` | `agents/cosmos-agent.md` | 子代理模板改名 `cosmos-agent` |
| `skills/poteto-help/` | `skills/cosmos-help/` | 帮助入口改名 `/cosmos-help` |
| `skills/setup-pstack/` | `skills/setup-cosmos/` | 模型/预算向导改名 `/setup-cosmos` |
| `docs/harness/claude-code.md` | `docs/harnesses.md` | 扩展为六工具统一映射手册 |
| `docs/guide/02-poteto-mode.md` | `docs/guide/02-cosmos-mode.md` | 指南章节名同步 |
| `~/.cursor/rules/pstack-models.mdc` | `~/.cosmos/models.toml` + `scripts/cosmos-models.py` | 改为极简声明式模型池（`use` + `fast` + `budget`），动态读取 Magpie 与 Cindy 目录自动推导全部角色与合法 effort |
| `skills/poteto-mode/playbooks/opening-a-pr.md` | [`skills/cosmos-mode/playbooks/pr.md`](../skills/cosmos-mode/playbooks/pr.md) + [`skills/pr/SKILL.md`](../skills/pr/SKILL.md) | 改名 `/pr`，PR 标题（`type(scope): 中文简述`）与结构化 6 段正文统一改为中文；默认开完 PR 即停，支持 `/pr merge` 安全门禁后 squash 直合并回读 `MERGED` |
| `@cursor-skill/poteto-mode-tools`, `@cursor-skill/statechart` | `@cosmos-skill/cosmos-mode-tools`, `@cosmos-skill/statechart` | `package.json` 与 `bootstrap.ts` 包名对齐 |

### 3. 六工具最小化适配（Codex / Claude Code / ZCode / Cindy / DSH / AGY）

1. **防重复加载安装拓扑（`scripts/install.sh`、`scripts/install.ps1`、`install.cmd`）**：
   - `~/.agents/skills/` 作为 **Codex / ZCode / Cindy / Deepseek Harness (DSH)** 共享唯一入口。
   - 严禁向 `~/.zcode/skills/` 和 `~/.codex/skills/` 写入软链，并在每次安装/卸载时自动清理仓库归属链接（保留第三方 skill 如 `podwise` 与 Codex `.system`）。
   - **Claude Code** 默认链接 `~/.claude/skills/` 与 `~/.claude/agents/`；若完全通过 Cindy 调用 Claude Code，可传 `--skip-claude-skills` / `-SkipClaudeSkills` 避免双重暴露。
   - **ZCode** 仅链接 `~/.zcode/agents/`（不链接 `~/.zcode/skills/`）。
   - **AGY** 安装到独立可开关插件目录 `~/.gemini/config/plugins/cosmos/`（`plugin.json` + `rules/AGENTS.md` + `skills/` + `agents/`），AGY 运行时按物理 `realpath` 去重。
2. **极简全局常驻规则（[`rules/AGENTS.md`](../rules/AGENTS.md)）与仓内契约（[`AGENTS.md`](../AGENTS.md)）**：
   - `rules/AGENTS.md` 收敛为 `1,697 B`（~424 tokens，带 `# cosmos:managed-policy` 标记与用户原有策略备份保护），仅注入：**默认中文回复规范** + **分级接手澄清规范（正式替代独立 `in-your-own-words`）** + **去重 skill 根目录声明** + **`~/.cosmos/models.toml` 动态解析指针** + **项目内落盘边界条款**（所有临时文件、测试产物、原型与本地 worktree 一律放当前项目 `.scratch/` 或 `.worktrees/`，禁止写入 `/tmp`、`%TEMP%`、`$HOME`/`%USERPROFILE%`）。
   - 新增项目根 [`AGENTS.md`](../AGENTS.md)，强制每次对本仓库技能、剧本、代理、脚本或全局策略的修改必须同步记录回本文档。
3. **彻底清除硬编码模型名，接入本机 Magpie + Cindy 动态多模型引擎（[`scripts/cosmos-models.py`](../scripts/cosmos-models.py)）**：
   - 清空全部多模型相关 skill 及代码 playbook 中的硬编码模型，并在 `validate-skills.py` 中加规则禁止回退。
   - 用户仅维护 `~/.cosmos/models.toml` 中的 `use` 主力列表、`fast` 轻量模型与 `budget`（默认全局 `budget = "highest"`，所有角色自动对齐各自模型支持的最高合法 `supported_reasoning_levels`，取消 `fast` 角色静默降档；支持 `[roles]` / `[roles.<role>]` 与 `[role_efforts]` 按角色精确覆盖）。
   - `cosmos-models.py` 运行时结合本机 **Magpie** 与 **Cindy** 目录：
     - 穿透代理渠道前缀识别真实底层厂商；新增一等只读角色 **`advisor`** 与 **`reviewer`**（3+ 厂商池下自动组成三方异厂商）；
     - 精确对齐 Cindy Orca MCP `create_worker` Zod Schema：`agent` 严格限定为 `claude-code | codex | pi | acp`，支持用户优先的 `[cindy.engines]`、插件/ACP 路由 **`[cindy.providers]`**（自动注入 `provider_id`）及 Cindy 实机合法档位 **`[cindy.efforts]`**，完整遵循 `start_team -> list_workers -> list_available_models -> create_worker -> send_to_worker`（自动回报、禁止轮询）；
     - 单厂商宿主执行只读评审（`cross_judge` / `advisor` / `reviewer`）时，通过 `cosmos-models.py judge --role <role>` 走本机 Magpie 网关调用真异厂商模型。
4. **移除 Cursor 工具/插件依赖**：
   - `Task` / `AskQuestion` / `TodoWrite` 改为通过 `docs/harnesses.md` 映射到 `spawn_agent`（Codex）、`Agent`（Claude Code / ZCode）、`invoke_subagent` / `ask_question` / `update_steps`（AGY）等。
   - `cursor-team-kit`（`/deslop`、`control-ui`、`control-cli`）替换为 `unslop` + `no-comments` 及项目原生 `verify-*` skill / 测试驱动；Cursor `environment: "cloud"` 替换为各宿主隔离 git worktree（或 AGY `Workspace: "share"`/`"branch"`）；Cursor `/loop` 替换为 watcher / `schedule` / 轮询机制。
   - `.cursor/skills/` 与 `~/.cursor/projects/*/` 替换为 `.agents/skills/` 及 `docs/harnesses.md` §4 定义的各工具当前工作区会话路径。
   - 删除 `agents/cosmos-agent.md` 原 `model:` frontmatter 硬编码字段，避免跨工具报错。
5. **已落地的新增工作流与验证收敛**：
   - **实验 A 完成裁减**：删除 24 个 `principle-*` 独立目录并取消“引用前先完整阅读对应 leaf `SKILL.md`”强制条款，保留 `cosmos-mode/SKILL.md` 内联原则索引（57 → 33 skills）。
   - **新增 [`prd-drive`](../skills/cosmos-mode/playbooks/prd-drive.md) 长程 PRD 串行工作流**：在独立功能分支切 `TASKS.md` 状态机、主 Agent 自上而下逐条亲自实现（零并行代码冲突）、绑定 Cindy Orca 常驻只读 `advisor`（仅 4 检查点）与 `reviewer`（≤5 轮 / `[!]` 熔断）、单条只做本地 commit，整支分支验证并输出验收核对表后停下交由用户手动触发 `/pr`。
   - **中文 [`/pr`](../skills/pr/SKILL.md) 与全生命周期 [`README.md`](../README.md)**：支持默认中文 6 段式 PR 开完即停及 `/pr merge` 安全门禁直合（squash 合入 + 回读 `MERGED` + 同步主干）；重写开发者指南（含全生命周期 Mermaid 流程图、全部 35 Skill 与 23 Playbook 逐一中文手册）。
   - **新增 0→1 前置需求技能 [`/prd`](../skills/prd/SKILL.md)**（34 → 35 skills）：融合决策树拷问（Grill）、意图与硬停双门禁（Spec）及 `advisor` 异厂商交叉审定，输出根目录 `PRD.md` + `TechStack.md` 并衔接 `prd-drive`（明确拒绝用于已有老项目日常改动）。
   - 暂未直接强制并入 `CosmosSkills` 的 `shell-guardrails` 危险命令拦截 hook，以及 `ub-mode` 的 `CRAP < 10` / `mutator` 门禁。

---

## 二、高 Token 消耗与多模型风险点处理状态

| 流程 / 设计 | Token 与跨工具痛点 | 当前处理状态 |
| --- | --- | --- |
| **1. `cosmos-mode` + 24 个 `principle-*` 强制全文读取** | 每次命中原则额外读 leaf `SKILL.md`，catalog frontmatter 体积膨胀且实测 20/24 从未打开 | **已解决**：按实验 1 裁剪全部 24 个独立目录，改为内联索引，目录常驻体积下降 ~40% |
| **2. `/arena`（3 候选 + 1 跨厂商评委 + 回贴）** | 单次触发至少 4 个独立长上下文子代理并行输出，加上主代理全量通读每个候选产出 | 保留（高 token 场景：仅重大选型按需点名） |
| **3. `/interrogate`（多模型对抗审查 + 各自独立跑 repro）** | 对 diff 启动 N 个写入型 worktree 子代理并行写复现脚本并运行，主代理逐一复核 | 保留（日常长程 `PRD.md` 改由省 token 的常驻 `prd-drive` `reviewer` 替代） |
| **4. `/swarm` / `autopilot-full`（全并发 + 每 PR 独立验真 swarm）** | 大并发 `N` worker；`autopilot-full` 还会挂小时级巡检 loop，token 随队列长度线性爆炸 | 保留（建议优先用 `prd-drive` / `autopilot-stack`，通过 `[role_efforts]` 单独调低耗时角色档位） |
| **5. 硬编码 Cursor 专属模型名（跨工具不兼容）** | Claude Code / ZCode / Codex / Cindy / DSH / AGY 模型名与引擎规则各异 | **已解决**：全仓清零硬编码并加 `validate-skills.py` 门禁；统一改为 `~/.cosmos/models.toml`（`budget = "highest"` + `[roles]` + `[role_efforts]` + `[cindy.engines]`）+ Cindy Orca Schema 对齐 |

---

## 三、待实测与后续演进清单

1. **实验 A（已完成并裁减）：24 个 `principle-*` 目录与“先读全文”条款消融**
   - 结论（见 [`docs/ablation-eval-1.md`](./ablation-eval-1.md)）：Arm A (`full-leaf`) vs Arm B (`inline-only`) 均 6/6 `SUCCESS`，中位数 **89.5 vs 89.5（+0.00 < +2.0）**，且 20/24 个原则文件一次未打开。已裁减 24 个 `principle-*` 独立目录，保留内联索引。
2. **实验 B：默认 `highest` vs `high` / `[role_efforts]` 性价比实测**
   - 已实现全局默认 `budget = "highest"` 与 `[role_efforts]`、`[roles.<role>]` 按角色细粒度控制；后续可实测核心实现走 `highest` 与 `advisor` / `swarm_workers` 降档在总耗时与 token 上的最优配比。
3. **实验 C：`CosmosSkills` 强门禁融合（危险命令 Hook）**
   - 中文 `/pr` 与前置 `/prd`（已融合 Grill + Spec 双门禁精髓）均已落地；仅剩 `shell-guardrails` 危险命令拦截 hook 待评估是否六端按需接入。
4. **实验 D：`ub-mode` 硬指标门禁融合**
   - 实测评估在代码任务中引入 `CRAP < 10`（复杂度-覆盖率阈值）、`dryer < 0.8`、mutation testing 及 `First Make it Work → Make it Right` 分步门禁的实际收益与耗时代价。
5. **实验 E：多平台代码托管 CI/CD 适配（Gitee / 阿里云效 Codeup + Flow / GitLab）**
   - 基于现有 [`skills/cosmos-mode/scripts/watch-pr/types.ts`](../skills/cosmos-mode/scripts/watch-pr/types.ts) 中的 `GitHubReader` 只读接口，抽离通用 `ForgeReader` + `ForgeActions` 适配层（不改动 `policy.ts` 纯状态机），使 `/pr`、`babysit`、`shipping` 平滑兼容 Gitee、阿里云效及私有 GitLab。
6. **实验 F：多模型协作面板（`/arena` / `/interrogate`）vs 常驻 `prd-drive` 性价比实测**
   - 在 Cindy（多引擎调度）与单引擎工具下分别测量：多模型 `/arena` vs `prd-drive` 常驻异厂商 `advisor` + `reviewer` 的真实缺陷检出率与 token/耗时比。
