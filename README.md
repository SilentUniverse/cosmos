# cosmos

面向 **Codex、Claude Code、ZCode、Cindy、Deepseek Harness（DSH）、Antigravity（AGY）** 六大 AI 编程工具的跨端工程工作流（基于 [`pstack` v0.15.51](https://github.com/cursor/plugins/tree/main/pstack) 适配与实证裁剪）。

**核心特点：**
- **装一次，六端通用不重复加载**：技能统一软链到共享根目录，不向 `~/.zcode/skills/` 和 `~/.codex/skills/` 写入重复目录。
- **不硬编码模型名**：所有模型与推理强度都在 `~/.cosmos/models.toml` 声明，由 [`scripts/cosmos-models.py`](./scripts/cosmos-models.py) 结合本机 **Magpie** 与 **Cindy** 动态解析；全局默认取各模型最高合法 effort，支持按角色覆盖。
- **轻上下文、只留验证有效的规范**：常驻策略仅 `1.3 KB`；经盲评消融实验（[`docs/ablation-eval-1.md`](./docs/ablation-eval-1.md)）裁剪 24 个零收益独立原则文件，保留 **34 个高频 Skill + 2 个代理 + 23 个 Playbook**。

---

## 一、3 分钟快速开始

### 1. 安装

**macOS / Linux：**

```bash
./scripts/install.sh
```

常用参数：
- `--dry-run`：只预览软链和策略写入位置，不改动磁盘
- `--skip-claude-skills`：只在 Cindy 里调用 Claude Code 时跳过 `~/.claude/skills/`，避免双份显示
- `--skills-only`：只装 Skill 与 AGY 插件，不覆盖各工具现有全局规则文件
- `--force` / `--uninstall`：强制覆盖（先备份）或干净卸载

**Windows（PowerShell / CMD）：**

```cmd
install.cmd
```

或运行 [`scripts/install.ps1`](./scripts/install.ps1)（自动创建目录 Junction，无需管理员权限）：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
```

### 2. 配置模型池（`~/.cosmos/models.toml`）

运行 [`/setup-cosmos`](./skills/setup-cosmos/SKILL.md) 交互式生成，或直接编辑 `~/.cosmos/models.toml`（改完即生效）：

```toml
# 全局默认 highest：每个角色自动使用对应模型在 Magpie/Cindy 中支持的最高档位
budget = "highest"

# 日常主力模型池（顺序即优先级）：
# 第 1 个负责主写代码/设计；异厂商模型自动担任 reviewer / advisor；前 3 个异厂商构成 arena 面板
use = [
  "codex/gpt-6.2-astra",
  "zcode/GLM-5.4",
  "opencode-go/gemini-4-argon",
  "opencode-go/deepseek-v4-pro",
]
fast = "zcode/GLM-5.3-Flash"
magpie_judge_bridge = true

# [可选] 按角色覆盖模型（支持 [roles.<role>] 精细指定 agent / provider_id / effort / fast）
[roles]
# reviewer = "codex/gpt-6.2-astra"

# [roles.advisor]
# agent = "claude-code"   # 仅允许 claude-code | codex | pi | acp
# model = "zcode/GLM-5.4"
# effort = "medium"
# fast = false

# [可选] 仅对需要省成本/提速的角色调低 effort，未写的保持全局 highest
[role_efforts]
# swarm_workers = "low"
```

随时检查最终生效路由：

```bash
python3 ~/.cosmos/cosmos-models.py discover         # 看本机 Magpie / Cindy 可用模型
python3 ~/.cosmos/cosmos-models.py status           # 看各角色当前解析到的模型与 effort
python3 ~/.cosmos/cosmos-models.py status --harness cindy
```

### 3. 日常只需记住 4 个核心入口

1. [`/cosmos-mode`](./skills/cosmos-mode/SKILL.md)：日常研发总入口，说出目标和验收条件即可自动路由对应 Playbook。
2. [`/pr`](./skills/pr/SKILL.md)：收尾清理 diff、提中文 PR（开完即停）；加参数 `/pr merge` 或 `/pr merge #<编号>` 可在做完安全门禁校验后直接合入并同步主干。
3. [`/setup-cosmos`](./skills/setup-cosmos/SKILL.md)：切换或调整多模型池、默认 effort。
4. [`/cosmos-help`](./skills/cosmos-help/SKILL.md)：随时查哪个场景该用哪个 Skill。

---

## 二、日常开发怎么用？（5 大高频场景）

### 场景 1：照着 `PRD.md` 做新项目或大需求（推荐 [`prd-drive`](./skills/cosmos-mode/playbooks/prd-drive.md)）

**适合：** 需求文档清楚、想一条条稳扎稳打写完（尤其配合 Cindy Orca 常驻顾问和审校）。

- **怎么工作**：
  1. 自动检查分支，在**独立功能分支**开工（绝不直接往 `main` 提交或推代码）；
  2. 先把 `PRD.md` 按章节拆成有序 `TASKS.md` 作为进度状态机，方便长任务断线续跑；
  3. **主 Agent 亲自串行实现每一条**（不开多余 worktree，不并行写代码互相踩）；
  4. **两个常驻只读异厂商 Worker 复用到底**：
     - **`reviewer`**：每条改完发完整 `git diff` 给它找遗漏/缺测（严禁用“建议增强”打回，最多 5 轮，第 5 轮仍不过标 `[!]` 留痕继续）；
     - **`advisor`**：只在 4 个节点介入——① 拆完 `TASKS.md` 动手前、② 同条被 `reviewer` 第 2 次打回、③ 调试 2 轮找不到根因、④ 全部做完终审；
  5. 每条过审只做本地 `git commit`（不自动 `push`）；全部分支整体验证 + `advisor` 终审并输出 `[x]`/`[!]` 核对表后**停下，由你手动 `/pr`**。

**直接对 Agent 说：**

```text
/cosmos-mode prd-drive 基于 PRD.md 完整实现，在独立分支按 TASKS.md 逐条推进并通过 reviewer/advisor 检查，整支分支验证完成后输出验收表停下等我手动 PR。
```

---

### 场景 2：已有项目接新需求

1. **先摸清代码与影响面**：刚接手先跑 `/ketchup` 或 `/how`，改动核心逻辑前跑 `/blast-radius`。
2. **开始实现**：直接给 `/cosmos-mode` 下明确目标和验真标准：

```text
/cosmos-mode 在现有导出模块新增 JSON 输出格式。要求原文本输出字节完全一致、新增单测覆盖边界情况，并跑真实命令行验证给我看输出。
```

3. **复杂界面/重要逻辑先搭验真**：有前端或 CLI 交互时，跑一次 `/create-verification-skill` 生成项目专属的 `.agents/skills/verify-<app>/`，后续所有改动都能一键端到端自动验真。

---

### 场景 3：排查与修复复杂 Bug

不要一上来盲改代码，让 `/cosmos-mode` 走证据驱动排查（`bug-fix` / `investigation` / `runtime-forensics`）：

```text
/cosmos-mode 登录重试后会重复发两条通知。先复现问题并定位根因，先别改架构；补一条失败复现测试再修复，修复前后运行输出都要贴出来。
```

如果两轮仍找不到根因，可切 `/figure-it-out` 或让 `advisor` 介入排查。

---

### 场景 4：重构、性能优化与关键架构选型

- **结构重构**：`/cosmos-mode 重构 <模块>，保持对外行为不变，先补行为锁定测试再动结构`。
- **性能排查**：`/cosmos-mode 排查 <接口> 慢查询，用 /benchmark-checklist 校验优化前后数据`。
- **高成本攻坚技能（按需显式点名，平时别乱开）**：
  - 跨模块定边界：`/architect`；并发/离线同步状态机校验：`/statechart`；
  - 重大技术选型让多模型各自写原型 PK：`/arena`；高风险 diff 对抗写复现抓 Bug：`/interrogate`；
  - 大规模可拆分独立任务并行刷：`/swarm`。

---

### 场景 5：提中文 PR、盯 CI 与合入

1. **本地开发/自测完，手动提 PR 或直接合入**（[`playbooks/pr.md`](./skills/cosmos-mode/playbooks/pr.md) / [`/pr`](./skills/pr/SKILL.md)）：
   ```text
   /pr                 # 只开正式中文 PR，开完即停，不会擅自合入
   /pr merge           # 当前分支无未决阻断且检查通过后，开 PR/复用 PR 并直接 squash 合入 + 删分支 + 同步主干
   /pr merge #123      # 对指定 PR 做完冲突/审批/CI 门禁校验后直接 squash 合入并回读验真
   ```
   提交 PR 前会自动整理 commit → 跑 `/unslop` 和 `/no-comments` 清废话与冗余注释 → 推送功能分支 → 用中文 `type(scope): 简述` 与结构化中文正文打开正式 PR；只有你明确写出 `merge` / `合入` 时才触发直接合入与回读验真（绝不 `--admin` 绕过门禁）。
2. **PR 提交后盯评论与 CI**（[`babysit.md`](./skills/cosmos-mode/playbooks/babysit.md)）：
   ```text
   /cosmos-mode babysit check 这个 PR
   ```
   （或 `drive` 模式自动修合理评审意见并等 CI 绿灯，同样停在合入审批前。）
3. **验证后合入栈**（[`shipping.md`](./skills/cosmos-mode/playbooks/shipping.md)）：对多个堆叠 PR，要求独立 verifier 逐个验真后自底向上合入。

---

## 三、常用 Skill 速查表

| 我想做什么 | 直接用什么 | 说明 |
| --- | --- | --- |
| 日常写功能 / 修 Bug / 重构 / 排查 | **`/cosmos-mode`** | 总调度器，自动匹配 23 个 Playbook 并内联应用 24 条工程原则 |
| 按 `PRD.md` 长程串行交付 | **`/cosmos-mode prd-drive`** | `TASKS.md` 状态机 + 常驻 `advisor`/`reviewer` + 功能分支收口 |
| 清理 diff 并提中文 PR / 校验后直合 | **`/pr`** · **`/pr merge`** | 默认开中文 PR 即停；加 `merge` 校验通过后直接 squash 合入 |
| 刚接手仓库 / 忘记刚改了啥 | `/ketchup` · `/how` · `/recall` | 快速补课、查逻辑、检索近期会话上下文 |
| 需求描述太虚，先对齐清楚 | `/sharpen` · `/reframe` · `/why` | 细化验收标准、重构假需求、追查历史设计原因 |
| 改关键代码前怕改炸别处 | `/blast-radius` · `/tdd` | 查影响面并跑出安全性证据；红-绿-重构测试驱动 |
| 系统设计与形式化校验 | `/architect` · `/statechart` | 定接口边界与数据模型；TLA+/Lean 状态机校验 |
| 跑分防假象 / 清理 AI 废代码 | `/benchmark-checklist` · `/unslop` · `/no-comments` | 7 问核查性能数字；清除多余防御代码和废话注释 |
| 为当前项目生成端到端验真能力 | `/create-verification-skill` · `/maintain-verification-skill` | 在 `.agents/skills/` 生成并维护项目专属 `verify-*` 技能 |
| 多模型竞标 / 对抗审计 / 并行分片 | `/arena` · `/interrogate` · `/swarm` | **高 token 消耗**，仅核心选型、高危变更或可独立分片时使用 |
| 团队规范纠偏 & 精简文档 | `/correct` · `/no-prose` | 把重复口头要求固化成 lint/测试，并靠盲评删冗长规则 |

---

## 四、六工具共享与防重复机制

详细工具映射、Cindy Orca 协议与会话日志路径见 [`docs/harnesses.md`](./docs/harnesses.md)：

| 工具 | Skill 读取位置 | 子代理 / 多模型方式 | 注意事项 |
| --- | --- | --- | --- |
| **Codex** | `~/.agents/skills/` | 原生 `spawn_agent` 直传 Magpie 模型与 effort | 严禁写入 `~/.codex/skills/` |
| **Claude Code** | `~/.claude/skills/` & `agents/` | 原生 `Agent`；跨厂商评审自动桥接本地 Magpie 网关 | 若只走 Cindy 调度可加 `--skip-claude-skills` |
| **ZCode** | `~/.agents/skills/` + `~/.zcode/agents/` | 原生 `Agent` + Magpie 网关 | 严禁写入 `~/.zcode/skills/` |
| **Cindy** | `~/.agents/skills/` | 一次性任务走引擎原生子代理；持久 `advisor`/`reviewer` 走 Orca `create_worker` + `send_to_worker`（等自动回报，不轮询） | `create_worker` 的 `agent` 严格限定为 `claude-code \| codex \| pi \| acp` |
| **Deepseek Harness (DSH)** | `~/.agents/skills/` | 原生多 Provider 子代理（读 `~/.dsh/settings.yaml`） | 直接复用共享目录 |
| **Antigravity (AGY)** | `~/.gemini/config/plugins/cosmos/` | `invoke_subagent`；跨厂商只读盲评自动桥接 Magpie 网关 | 按物理路径自动与 `~/.agents/skills/` 去重 |

---

## 五、仓内自检与延伸文档

修改本仓库自身 skill、脚本或规则后，运行：

```bash
python3 scripts/validate-skills.py
python3 -m unittest discover -s tests -v
```

- 六工具映射与 Cindy Orca 协议：[`docs/harnesses.md`](./docs/harnesses.md)
- 相对原生 `pstack` 的改动清单：[`docs/pstack-adaptations.md`](./docs/pstack-adaptations.md)
- 盲评消融实验报告（57 → 33 skills 裁剪实证）：[`docs/ablation-eval-1.md`](./docs/ablation-eval-1.md)
- 详细英文使用指南（上游参考）：[`docs/guide/README.md`](./docs/guide/README.md)
- **License**: MIT（基于上游 [`cursor/plugins/pstack`](https://github.com/cursor/plugins/tree/main/pstack) 演进）
