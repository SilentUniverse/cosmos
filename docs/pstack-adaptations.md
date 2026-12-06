# Cosmos 相对原生 `pstack` 的改动说明与待实测清单

本文档记录 `cosmos` 仓库基于上游 `cursor/plugins/pstack`（v0.15.51，基线提交 `39680ff`）所做的精确裁剪、重命名、六工具（Codex / Claude Code / ZCode / Cindy / Deepseek Harness / AGY）最小化适配，以及**刻意保留原生设计、待后续实测验证后再决定是否精简或融合**的项目。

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
| `skills/principle-*/` | 24 目录 (24 文件) | 经实验 1 盲评消融（[`docs/ablation-eval-1.md`](./ablation-eval-1.md)）证实独立 leaf 与强制读全文带来 `+0.00` 中位数增益且 20/24 从未打开，按预注册规则裁减；保留 `cosmos-mode` 内联原则索引（57 → 33 skills） |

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
| `@cursor-skill/poteto-mode-tools`, `@cursor-skill/statechart` | `@cosmos-skill/cosmos-mode-tools`, `@cosmos-skill/statechart` | `package.json` 与 `bootstrap.ts` 包名对齐 |

### 3. 六工具最小化适配（Codex / Claude Code / ZCode / Cindy / DSH / AGY）

1. **防重复加载安装拓扑（`scripts/install.sh`、`scripts/install.ps1`、`install.cmd`）**：
   - `~/.agents/skills/` 作为 **Codex / ZCode / Cindy / Deepseek Harness (DSH)** 共享唯一入口。
   - 严禁向 `~/.zcode/skills/` 和 `~/.codex/skills/` 写入软链，并在每次安装/卸载时自动清理仓库归属链接（保留第三方 skill 如 `podwise` 与 Codex `.system`）。
   - **Claude Code** 默认链接 `~/.claude/skills/` 与 `~/.claude/agents/`；若完全通过 Cindy 调用 Claude Code，可传 `--skip-claude-skills` / `-SkipClaudeSkills` 避免双重暴露。
   - **ZCode** 仅链接 `~/.zcode/agents/`（不链接 `~/.zcode/skills/`）。
   - **AGY** 安装到独立可开关插件目录 `~/.gemini/config/plugins/cosmos/`（`plugin.json` + `rules/AGENTS.md` + `skills/` + `agents/`），AGY 运行时按物理 `realpath` 去重。
2. **极简全局常驻规则（`rules/AGENTS.md`）**：
   - 从原生多处分散规则收敛为一份极小（<1 KB，带 `# cosmos:managed-policy` 标记与用户原有策略备份保护）的全局指令，仅注入：**默认中文回复规范（保留代码/路径/命令/日志原文）** + **去重 skill 根目录声明** + **`~/.cosmos/models.toml` 动态解析指针**。
3. **彻底清除硬编码模型名，接入本机 Magpie + Cindy 动态多模型引擎（`scripts/cosmos-models.py`）**：
   - 清空全部 8 个多模型相关 skill（`setup-cosmos`、`cosmos-mode`、`arena`、`interrogate`、`swarm`、`show-me-your-work`、`no-prose`、`recall`）及 6 个代码 playbook 中的硬编码模型（如 `claude-opus-5-5-xhigh-fast`、`claude-fable-5-2-high`、`gemini-4-neon-xhigh`），并在 `validate-skills.py` 中加规则禁止回退。
   - 用户仅维护 `~/.cosmos/models.toml` 中的 `use` 主力列表、`fast` 轻量模型与 `budget`（支持可选 `[roles]` 和 `[cindy.engines]` 覆盖）；`cosmos-models.py` 运行时实时结合本机 **Magpie**（`127.0.0.1:3425/v1/models`、`~/.codex/magpie-desktop-models.json`、`~/.config/magpie/settings.json`、`~/.dsh/settings.yaml`）与 **Cindy**（`claude-code` / `codex` / `pi` 引擎映射）：
     - 穿透代理渠道前缀识别真实底层厂商（OpenAI / Zhipu / Google / Anthropic / DeepSeek / Moonshot / xAI），确保 `cross_judge` 真正异厂商隔离；
     - 自动将 `budget` 对齐到各模型真实支持的 `supported_reasoning_levels`；
     - 在独立 Claude Code / AGY 等单厂商宿主执行只读异厂商盲评（`cross_judge`）时，支持通过 `cosmos-models.py judge` 走本机 Magpie 网关调用真异厂商模型，而写代码仍走宿主原生子代理。
4. **移除 Cursor 工具/插件依赖**：
   - `Task` / `AskQuestion` / `TodoWrite` 改为通过 `docs/harnesses.md` 映射到 `spawn_agent`（Codex）、`Agent`（Claude Code / ZCode）、`invoke_subagent` / `ask_question` / `update_steps`（AGY）等。
   - `cursor-team-kit`（`/deslop`、`control-ui`、`control-cli`）替换为 `unslop` + `no-comments` 及项目原生 `verify-*` skill / 测试驱动；Cursor `environment: "cloud"` 替换为各宿主隔离 git worktree（或 AGY `Workspace: "share"`/`"branch"`）；Cursor `/loop` 替换为 watcher / `schedule` / 轮询机制。
   - `.cursor/skills/` 与 `~/.cursor/projects/*/` 替换为 `.agents/skills/` 及 `docs/harnesses.md` §4 定义的各工具当前工作区会话路径。
   - 删除 `agents/cosmos-agent.md` 原 `model:` frontmatter 硬编码字段，避免跨工具报错。
5. **已通过实验 1 收敛的部分**：
   - 实验 A 已完成裁减：删除 24 个 `principle-*` 独立目录并取消 "引用原则前先完整阅读对应 leaf `SKILL.md`" 强制条款，保留 `cosmos-mode/SKILL.md` 内联原则索引（57 → 33 skills）。
   - 暂未直接强制并入 `CosmosSkills` 的 `/spec` 拦截门禁、`/pr` 约定与 `ub-mode` 的 `CRAP < 10` / `mutator` 门禁。

---

## 二、高 Token 消耗与多模型风险点提示（供确认优化方向）

| 流程 / 设计 | Token 与跨工具痛点 | 原生默认设定 |
| --- | --- | --- |
| **1. `cosmos-mode` + 24 个 `principle-*` 强制全文读取** | 单次 `cosmos-mode` 主体 ~12 KB（~3K tokens），若每命中原则都完整读取 leaf `SKILL.md`（每个 0.6–1.5 KB）+ playbook，启动税极高 | 默认保留 |
| **2. `/arena`（3 候选 + 1 跨厂商评委 + 回贴）** | 单次触发至少 4 个独立长上下文子代理并行输出，加上主代理全量通读每个候选产出 | 默认 `fable-5-2-high` + `opus-5-5-high-fast` + `gemini-4-neon-xhigh` |
| **3. `/interrogate`（多模型对抗审查 + 各自独立跑 repro）** | 对 diff 启动 N 个写入型 worktree 子代理并行写复现脚本并运行，主代理逐一复核 | 同 `arena` 多模型池 |
| **4. `/swarm` / `autopilot-full`（全并发 + 每 PR 独立验真 swarm）** | 大并发 `N` worker；`autopilot-full` 还会挂小时级巡检 loop，token 随队列长度线性爆炸 | `claude-opus-5-5-high-fast` / `xhigh` |
| **5. 硬编码 Cursor 专属模型名（跨工具不兼容）** | Claude Code / ZCode 只认 `opus`/`sonnet`/`haiku`，Codex 认 GPT/Codex，DSH 认 DeepSeek，AGY 只认 `inherit`/`pro`/`flash`/`flash_lite`；多工具共享统一配置必须解决"单一供应商无跨厂商模型"与"slug 转换"问题 | 目前已通过 `docs/harnesses.md` 映射表 + 降级阶梯兜底，尚未改为纯能力槽位抽象 |

---

## 三、待实测验证的优化与融合候选清单

以下项目均按 `no-prose` / `eval` 盲测消融思路记为待实测实验，**在未跑出真实对比数据前暂不直接改动原生逻辑**：

1. **实验 A（已完成并执行裁减）：24 个 `principle-*` 目录合并与"先读全文"条款消融**
   - 结论（见 [`docs/ablation-eval-1.md`](./ablation-eval-1.md)）：Arm A (`full-leaf`) vs Arm B (`inline-only`) 均 6/6 `SUCCESS`，中位数 **89.5 vs 89.5（+0.00 < +2.0）**，且 20/24 个原则文件一次未打开。已裁减 24 个 `principle-*` 独立目录（57 → 33 skills），保留内联索引。
2. **实验 B：`~/.cosmos/models.json` 抽象能力槽位 vs `pstack` 原生角色名**
   - 借鉴 `CosmosSkills` 的 `heavy / standard / light / visual` 四槽位抽象，解决 Codex / Claude Code / ZCode / Cindy / DSH / AGY 六工具混用时硬编码 `claude-opus-5-5-xhigh-fast` 与默认 `large (xhigh)` 预算偏高的问题；实测对比 `medium (high)` 与四槽位路由在质量与成本上的差异。
3. **实验 C：`CosmosSkills` 强门禁与习惯融合**
   - 实测评估是否合入 `/spec` Stage 1 需求澄清门禁、`/pr` 中文 Conventional Commit 规范及 `shell-guardrails` 危险命令拦截 hook。
4. **实验 D：`ub-mode` 硬指标门禁融合**
   - 实测评估在代码任务中引入 `CRAP < 10`（复杂度-覆盖率阈值）、`dryer < 0.8`、mutation testing 及 `First Make it Work → Make it Right` 分步门禁的实际收益与耗时代价。
5. **实验 E：多模型协作面板（`/arena` / `/interrogate`）性价比实测**
   - 在 Cindy（多引擎调度）与单引擎工具下分别测量：多模型 `/arena` vs 单强模型独立双轮自审的真实缺陷检出率与 token/耗时比。
