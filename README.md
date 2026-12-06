# cosmos

面向 **Codex、Claude Code、ZCode、Cindy、Deepseek Harness（DSH）、Antigravity（AGY）** 六大 AI 编程工具的跨端工程工作流（基于 [`pstack` v0.15.51](https://github.com/cursor/plugins/tree/main/pstack) 适配与实证裁剪）。

**核心特点：**
- **装一次，六端通用不重复加载**：技能统一软链到共享根目录，不向 `~/.zcode/skills/` 和 `~/.codex/skills/` 写入重复目录。
- **不硬编码模型名**：所有模型与推理强度都在 `~/.cosmos/models.toml` 声明，由 [`scripts/cosmos-models.py`](./scripts/cosmos-models.py) 结合本机 **Magpie** 与 **Cindy** 动态解析；全局默认取各模型最高合法 effort，支持按角色覆盖。
- **轻上下文、只留验证有效的规范**：常驻策略仅 `1.3 KB`；经盲评消融实验（[`docs/ablation-eval-1.md`](./docs/ablation-eval-1.md)）裁剪 24 个零收益独立原则文件，保留 **35 个高频 Skill + 2 个代理 + 23 个 Playbook**。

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

> 完整的 **5 大角色分类与自动推导规则**、**`[roles]` / `[role_efforts]` 精细覆盖**、**Cindy ACP / Provider / Effort 改法**及**命令行一键修改与恢复默认**，见下方 [七、多模型角色路由与自定义改法](#七多模型角色路由与自定义改法)。

### 3. 日常只需记住 4 个核心入口

1. [`/cosmos-mode`](./skills/cosmos-mode/SKILL.md)：日常研发总入口，说出目标和验收条件即可自动路由对应 Playbook。
2. [`/pr`](./skills/pr/SKILL.md)：收尾清理 diff、提中文 PR（开完即停）；加参数 `/pr merge` 或 `/pr merge #<编号>` 可在做完安全门禁校验后直接合入并同步主干。
3. [`/setup-cosmos`](./skills/setup-cosmos/SKILL.md)：切换或调整多模型池、默认 effort。
4. [`/cosmos-help`](./skills/cosmos-help/SKILL.md)：随时查哪个场景该用哪个 Skill。

---

## 二、先搞懂两个核心概念：Skill vs Playbook

| 概念 | 放在哪里 | 怎么触发 | 一句话理解 |
| --- | --- | --- | --- |
| **Skill（35 个）** | `skills/<name>/SKILL.md` | 输入斜杠命令直接调用（例如 `/prd`、`/pr`、`/tdd`、`/architect`） | **独立的专业工具/工序**。需要哪道工序就显式点名；为了省上下文，大多数重型 Skill 平时只保留一句简介，调用时才读全文 |
| **Playbook（23 个）** | `skills/cosmos-mode/playbooks/*.md` | **没有独立 `/命令`**，统一通过 **`/cosmos-mode <任务>`** 自动匹配进入 | **挂在 `/cosmos-mode` 下的分场景作战剧本**。平时完全不占任何上下文；你只需描述要修 Bug、重构还是照 `PRD.md` 开发，它会自动打开对应的那一份按步推进 |

---

## 三、全生命周期实战流程图（新项目 0→1 & 已有项目推进）

```mermaid
flowchart TD
    Entry["开始工程任务"] --> Fork{"新项目从 0 到 1 还是已有大量代码?"}

    Fork -->|"新项目 0 到 1"| N1["1. 需求破题与对齐: /reframe · /sharpen"]
    N1 --> N2["2. 运行 /prd: 拷问对齐 -> 起草 PRD.md + TechStack.md -> 异厂商交叉审定稿"]
    N2 --> N3["3. 架构边界与状态机: /architect · /statechart (重要选型可选 /arena)"]
    N3 --> N4["4. 落地实现: /cosmos-mode prd-drive (单主串行 + TASKS.md + advisor/reviewer) 或 prototype"]
    N4 --> N5["5. 沉淀项目自动验真: /create-verification-skill (+ 可选 /create-formal-verification-skill)"]

    Fork -->|"已有大量代码老项目"| O1["1. 摸清现状: /how · /why · /teach · /ketchup · /recall"]
    O1 --> O2["2. 改前先查影响面: /blast-radius (+ 模糊需求先 /sharpen)"]
    O2 --> O3{"选择任务剧本 / Skill"}
    O3 -->|"常规新功能"| O3a["/cosmos-mode feature (+ /tdd · /typescript-best-practices)"]
    O3 -->|"复杂/线上 Bug"| O3b["/cosmos-mode bug-fix / investigation / runtime-forensics (+ /figure-it-out)"]
    O3 -->|"存量重构"| O3c["/cosmos-mode refactoring (+ /blast-radius)"]
    O3 -->|"性能优化"| O3d["/cosmos-mode perf-issue / hillclimb (+ /benchmark-checklist)"]
    O3 -->|"可拆分批量任务"| O3e["/swarm (多 Worker 并行)"]
    O3a --> O4["4. 更新项目验真资产: /maintain-verification-skill · /maintain-formal-verification-skill"]
    O3b --> O4
    O3c --> O4
    O3d --> O4
    O3e --> O4

    N5 --> Gate["统一收口自审: /unslop · /no-comments · /technical-writing (高风险加 /interrogate)"]
    O4 --> Gate

    Gate --> PR{"交付阶段"}
    PR -->|"只开中文 PR"| PR1["/pr (整理提交 -> 开正式中文 PR -> 停下)"]
    PR -->|"盯 CI 与评审意见"| PR2["/cosmos-mode babysit (check / drive)"]
    PR -->|"门禁校验后直接合入"| PR3["/pr merge 或多 PR 栈 /cosmos-mode shipping"]

    PR1 --> Retro["复盘与规则自进化: /correct · /reflect · /no-prose · /automate-me"]
    PR2 --> Retro
    PR3 --> Retro
```

---

## 四、两条核心路线手把手（照抄就能用）

### 路线 A：接手一个新项目（从 0 到 1）

1. **先用 [`/prd`](./skills/prd/SKILL.md) 把需求拷问清楚并交叉审定双文档**（仅新项目 0→1 或超大独立功能使用；**已有老项目日常开发直接跳过此步**）：
   - 想法还模糊时可先跑 `/reframe` 找业界模型，再直接输入 `/prd <你的项目想法>`；
   - 它会自动完成：意图复述与 1–2 轮关键分叉拷问 → 起草根目录 `PRD.md` + `TechStack.md` → 自动发给 `advisor` 异厂商强模型交叉审查找遗漏/逻辑矛盾 → 修订定稿后**停下等你拍板**。
2. **核心接口或复杂状态提前定边界**：
   - 跨模块调用先过 `/architect` 画清数据结构和接口；涉及离线同步/支付状态/重试并发时补 `/statechart` 跑形式化检查；核心技术选型拿不准才按需开 `/arena`。
3. **照 `PRD.md` 稳扎稳打写完（推荐 `prd-drive`）**：
   - 在独立功能分支跑 `/cosmos-mode prd-drive`：先按 `PRD.md` 生成 `TASKS.md` 作为进度状态机，主 Agent 逐条亲自串行实现，常驻只读异厂商 `reviewer`（最多 5 轮、`[!]` 熔断）和 `advisor`（仅 4 检查点）全程把关，每条只做本地 `commit`。
4. **第一时间建项目自动验真**：
   - 首个可运行版本出来后，跑一次 `/create-verification-skill` 生成 `.agents/skills/verify-<app>/`，把“怎么启动、怎么点页面/跑命令、怎么抓证据”变成全团队一键复用的资产。
5. **整支分支验真后提交合入**：
   - 收尾过 `/unslop` + `/no-comments`，然后手动执行 `/pr`（只开中文 PR）或 `/pr merge`（门禁全绿后直接 squash 合入）。

### 路线 B：接手已有大量代码的老项目（日常迭代 / 修 Bug / 重构）

1. **先读懂再动手，千万别盲改**：
   - 刚进项目或看新模块：`/how <模块名>` 看运行链路，`/why <写法>` 查历史原因，想一次性系统学透用 `/teach`；
   - 中途切回来接着做：`/ketchup` 总结当前对话，`/recall` 从同项目历史会话捞回上下文。
2. **动手前先锁安全边界**：
   - 准备改公共函数/共享配置时，先跑 `/blast-radius` 找出真正证明不会改炸的那条测试或运行证据。
3. **80% 日常改动直接交给 `/cosmos-mode` 自动选剧本**：
   - **做新功能**：`/cosmos-mode 在现有导出模块新增 JSON 输出...`（自动走 `feature` 剧本）；
   - **修 Bug / 查线上故障**：`/cosmos-mode 登录重试后重复发通知，先复现再定位根因...`（自动走 `bug-fix` / `investigation` / `runtime-forensics` / `trace-forensics`）；
   - **只重构不改行为**：`/cosmos-mode 重构 <模块>，先写行为锁定测试再动结构`（自动走 `refactoring`）；
   - **性能优化**：`/cosmos-mode 优化 <接口> 延迟，用 /benchmark-checklist 校验前后数据`（自动走 `perf-issue` 或 `hillclimb`）；
   - **几十处无依赖机械修改**：`/swarm` 多 Worker 分片并行。
4. **老项目防退化 & 越用越聪明**：
   - 功能改了用户路径时跑 `/maintain-verification-skill` 同步更新 `verify-*`；
   - 发现 Agent 在该仓库老犯同一个错，立刻跑 `/correct` 写进 lint/类型/测试，彻底堵死；
   - 文档或规则越积越胖时，跑 `/no-prose` 做盲评瘦身。

---

## 五、全部 35 个 Skill 完整手册（按工程阶段分类）

### 1. 核心总控、配置与 PR 交付（4 个）

| Skill | 具体干嘛 | 什么时候用 | 成本 |
| --- | --- | --- | --- |
| [`/cosmos-mode`](./skills/cosmos-mode/SKILL.md) | 工程工作流总调度器：按任务自动匹配 23 个 Playbook，内联应用 24 条工程原则并按角色动态调用多模型 | 日常 80% 写功能、修 Bug、重构、查故障、跑 PRD 或盯 PR 时作为默认总入口 | 中 |
| [`/setup-cosmos`](./skills/setup-cosmos/SKILL.md) | 扫描本机 Magpie / Cindy 可用模型池并读写 `~/.cosmos/models.toml`（主力模型、fast 模型、全局或按角色 effort） | 首次安装、增删切换模型、或想单独调整某角色推理强度时 | 低 |
| [`/cosmos-help`](./skills/cosmos-help/SKILL.md) | 交互式路线向导与排障手册，帮你挑具体该用哪个 Skill / Playbook，并解释常见问题（如多端重复显示） | 拿不准该用哪个 Skill，或工作流跑偏想查怎么救场时 | 低 |
| [`/pr`](./skills/pr/SKILL.md) | 整理分支提交、清 AI 套话与注释，生成中文 `type(scope): 简述` 与结构化 6 段中文 PR；加 `merge` 参数做安全门禁后直接合入 | 开发验证完毕准备提交中文 PR（`/pr`），或确认检查全绿想一键安全合入（`/pr merge` / `/pr merge #编号`） | 低 |

### 2. 理解现状与老项目补课（5 个）

| Skill | 具体干嘛 | 什么时候用 | 成本 |
| --- | --- | --- | --- |
| [`/how`](./skills/how/SKILL.md) | 梳理指定模块的代码架构、运行链路、数据流以及归属包/分层位置 | 接手陌生仓库、改动前想搞懂某块代码怎么跑、或纠结新代码放哪一层时 | 低～中 |
| [`/why`](./skills/why/SKILL.md) | 沿着 Git 历史与上下文追查“某段代码/架构为什么长这样、以前踩过什么坑、数值阈值怎么定出来的” | 看到奇怪代码想删又不敢删、追查某次回归由来、或评估某项旧约定是否已过时时 | 低～中 |
| [`/teach`](./skills/teach/SKILL.md) | 综合 `how` 与 `why`，用开发者听得懂的平白语言与结构图一次性讲透一块复杂设计 | 需要给新同事/自己做某核心子系统深度导读，既想知道“怎么跑”又想知道“为什么这样设计”时 | 中 |
| [`/ketchup`](./skills/ketchup/SKILL.md) | 总结当前对话从你上一条消息以来到底改了什么、卡在哪、等你拍板什么 | 跑了很长一段任务回头一眼看懂现状，或准备做下一步决策前 | 低 |
| [`/recall`](./skills/recall/SKILL.md) | 只在当前项目工作区历史会话与记录里高速检索先前的背景、报错与已做决策 | 隔几天重开一个任务、跨工具换端续跑、或怀疑以前讨论过相同问题时 | 中 |

### 3. 需求澄清与架构设计（6 个）

| Skill | 具体干嘛 | 什么时候用 | 成本 |
| --- | --- | --- | --- |
| [`/prd`](./skills/prd/SKILL.md) | 先对需求做 1–2 轮追问拷问，再起草根目录 `PRD.md` + `TechStack.md`，自动交由 `advisor` 异厂商强模型交叉审查找矛盾并修订，最后**停下等你确认** | **仅从 0 到 1 新项目或非常大的独立新功能**使用（已有老项目日常改代码直接用 `/cosmos-mode`，不要开 `/prd`） | 中 |
| [`/reframe`](./skills/reframe/SKILL.md) | 当你描述不清想要什么时，借用跨领域专业术语帮你重新定义问题（附真实开源项目参考）并重写需求描述 | 新项目初期想法偏模糊、怀疑陷入 X-Y 伪问题、或不知道业界成熟叫法时 | 低 |
| [`/sharpen`](./skills/sharpen/SKILL.md) | 从顶尖专业工程师视角把你的原始想法挖掘、补全验收边界并改写成可直接喂给 `/cosmos-mode` 的高质量指令（**只改写不写代码**） | 给 Agent 下需求前觉得描述太虚、怕做偏或漏掉边界条件时 | 低 |
| [`/architect`](./skills/architect/SKILL.md) | 先设计核心数据类型、模块边界、函数签名与调用图并在实现时把关，不直接越权铺业务细节 | 跨文件/跨模块边界改动、需要从头设计子系统结构或防接口返工时 | 中 |
| [`/statechart`](./skills/statechart/SKILL.md) | 用 TLA+ / TLC 或 Lean 4 校验状态机/协议并发流转并画出 Mermaid 图，同时在真实代码里复现找出的路径漏洞 | 设计复杂离线同步、订单状态流、分布式锁、重试机制、权限状态迁移时 | 高 |
| [`/arena`](./skills/arena/SKILL.md) | 派多个不同模型并发实现同一难点的候选方案，再由异厂商裁判拆解融合各家最强部分（**高 token 消耗**） | 核心难点/架构关键选型存在多种可行路子、单模型一上手容易锁死在次优解时 | **极高** |

### 4. 编码实现与并发（4 个）

| Skill | 具体干嘛 | 什么时候用 | 成本 |
| --- | --- | --- | --- |
| [`/tdd`](./skills/tdd/SKILL.md) | 严格按“先写最小失败测试 → 最小实现通过 → 重构”节奏推进；遇到不适合单测的硬测场景直白建议更可信的实操命令 | 显式要做 TDD、修 Bug 先固化失败回归测试、或给核心纯逻辑写高保真单元测试时 | 低～中 |
| [`/typescript-best-practices`](./skills/typescript-best-practices/SKILL.md) | 注入 TypeScript 严格类型规范：判别联合、边界 `unknown` 解析、穷举检查、从 Schema 推导类型 | 阅读、编写或重构 `.ts` / `.tsx` 文件（尤其是接口契约与状态类型建模）时 | 低 |
| [`/figure-it-out`](./skills/figure-it-out/SKILL.md) | 面对无现成模板的大迁移/跨系统疑难改造，自动定验收标准、跑假设验证循环、按证据记录决策日志并推动完成 | 任务跨度极大、常规 23 个剧本都不贴合、或你打算放手让它长时间连续攻坚时 | 中～高 |
| [`/swarm`](./skills/swarm/SKILL.md) | 扇出 N 个隔离工作树 Worker 并行分片执行或并发探测，全部收敛后汇总成一份总报告（**高 token 消耗**） | 大规模无强依赖冲突的批量改造、全模块逐一功能验真、或并行排查多个独立方向时 | **极高** |

### 5. 验真、排雷与代码收口（11 个）

| Skill | 具体干嘛 | 什么时候用 | 成本 |
| --- | --- | --- | --- |
| [`/blast-radius`](./skills/blast-radius/SKILL.md) | 跳出当前 diff 往外搜全仓/跨包可能被改坏的调用点，并用实际运行测试证明安全性 | 修改公共基础函数/共享配置/删除旧 API 后、对看似很小的改动心里没底时 | 中 |
| [`/interrogate`](./skills/interrogate/SKILL.md) | 派多模型扮演对抗挑刺者分别在隔离目录写复现脚本攻击当前 diff，**只保留真正跑出失败的实锤缺陷**（**高 token 消耗**） | 高危核心变更、安全/并发改造、或 PR 合并前想找不同模型死磕盲区时 | **极高** |
| [`/benchmark-checklist`](./skills/benchmark-checklist/SKILL.md) | 用 7 个硬核追问审查一切性能数字（瓶颈限制、冷热缓存、对齐生产参数、物理上限等），揭穿“虚假加速” | 刚跑完压测或准备在 PR 里宣称“提速 X% / 降本 Y%”之前 | 低 |
| [`/unslop`](./skills/unslop/SKILL.md) | 清除代码与文档里的典型 AI 腔（冗余兜底防御、废话总结、空洞修饰、过度嵌套与机械排比） | 准备 commit 前对代码 diff 收口，或检查刚写好的 README / PR 说明时 | 低 |
| [`/no-comments`](./skills/no-comments/SKILL.md) | 召唤独立 `comment-sicko` 审查多余注释与临时变通注释（workaround），按根因修掉问题并删除废注释 | 提审前集中清理 AI 喜欢写的“解释代码干了什么”的注释与补丁注释时 | 低～中 |
| [`/show-me-your-work`](./skills/show-me-your-work/SKILL.md) | 维护结构化 `decision.tsv` 决策台账，并可配合异厂商评委事后审查长程自动执行是否走偏 | 长耗时/无人值守运行期间留存每一步决策依据，或事后复盘为什么做了某个改动时 | 中 |
| [`/create-verification-skill`](./skills/create-verification-skill/SKILL.md) | 调研项目启动/交互方式，在 `.agents/skills/verify-<app>/` 生成可驱动真实应用（UI/CLI/API）与 `features/` 映射的验真技能，并实跑证明可用 | 新项目首个可用版本成型，或老项目还没有一套稳定一键端到端验真手段时 | 中 |
| [`/maintain-verification-skill`](./skills/maintain-verification-skill/SKILL.md) | 定期或大改后核对项目里的 `verify-*` 技能与 `features/` 清单是否已经和最新代码脱节并修复 | 代码持续演进、新增页面/命令导致原有 `verify-*` 校验失真时 | 中 |
| [`/create-formal-verification-skill`](./skills/create-formal-verification-skill/SKILL.md) | 针对普通测试测不到的底层不变量/并发竞态，为项目生成基于模型检查或证明器的专属形式化验真技能 | 并发队列、事务状态机、解析器、资金账本或安全关键逻辑上线前 | 中～高 |
| [`/maintain-formal-verification-skill`](./skills/maintain-formal-verification-skill/SKILL.md) | 核对最近代码提交是否让原有形式化模型漂移，重新运行验证并区分“模型过期”还是“真出了代码 Bug” | 已形式化校验的核心模块经过需求改动、重构或合并之后 | 中 |
| [`/bro`](./skills/bro/SKILL.md) | 把上一条充斥专业术语的技术回复，直接翻译成零行话大白话让人秒懂 | Agent 上一条解释太绕、或者想快速把技术结论转给非技术同事看时 | 极低 |

### 6. 写作、复盘与规则自进化（5 个）

| Skill | 具体干嘛 | 什么时候用 | 成本 |
| --- | --- | --- | --- |
| [`/technical-writing`](./skills/technical-writing/SKILL.md) | 按 Diátaxis（教程/操作/解释/参考）与 Google 开发者文档规范编写或打磨高信噪比技术文档 | 写或重构 README、RFC、架构设计文档、使用手册与复杂 PR 说明时 | 低 |
| [`/correct`](./skills/correct/SKILL.md) | 针对 Agent 在某仓库反复犯的错，优先通过改架构 → 类型 → lint 错误提示 → 测试把它彻底堵死，文档放最后 | 你发现自己第 2 次用同一句话纠正 Agent（例如“又写死路径了”“又忘了跑校验”）时 | 中 |
| [`/no-prose`](./skills/no-prose/SKILL.md) | 盘点仓库里的规则/技能/文档，先把能机器检查的全改成 lint/测试并删散文，再用盲评消融证明剩余文本确实有用 | 项目 `AGENTS.md` / 规则越写越多导致上下文变慢、怀疑很多文档其实没起作用时 | 中～极高 |
| [`/reflect`](./skills/reflect/SKILL.md) | 回顾刚刚结束的实战会话记录，把真正踩出来的经验提炼成对现有 Skill 的精确微调（需你确认后改） | 刚打完一场硬仗，想把这次总结出的更佳套路沉淀进通用技能库时 | 低～中 |
| [`/automate-me`](./skills/automate-me/SKILL.md) | 从你的历史操作习惯提炼专属个人工作流 Skill，或把反复手工敲的组合流程自动化成技能 | 发现某套工作习惯天天要用、想固化成自己的专属 `-mode` 技能时 | 中 |

---

## 六、全部 23 个 Playbook 完整速查表（`/cosmos-mode` 内部作战剧本）

> Playbook 全部位于 [`skills/cosmos-mode/playbooks/`](./skills/cosmos-mode/playbooks/)，平时零上下文占用，直接用 **`/cosmos-mode <下面对应场景描述>`** 触发即可。

| 类别 | Playbook 文件 | 解决什么问题 & 典型口令 / 触发场景 |
| --- | --- | --- |
| **需求与研发** | [`prd-drive.md`](./skills/cosmos-mode/playbooks/prd-drive.md) | 按 `PRD.md` 拆 `TASKS.md`，单主在独立分支串行实现 + 常驻只读 `advisor`/`reviewer` 把关后手工 `/pr` |
| | [`feature.md`](./skills/cosmos-mode/playbooks/feature.md) | 常规新功能开发：查模块 → 定数据结构 → 分片/委托实现 → 实跑验证 → 提交 PR |
| | [`prototype.md`](./skills/cosmos-mode/playbooks/prototype.md) | 用最小抛弃型原型快速验证不确定的技术选型或交互方案（速度优先、先试错再按 `feature` 正式写） |
| | [`refactoring.md`](./skills/cosmos-mode/playbooks/refactoring.md) | 纯结构重构：先补行为锁定测试，再减冗余、迁移并删除旧 API、降阅读负担 |
| | [`multi-phase-plan.md`](./skills/cosmos-mode/playbooks/multi-phase-plan.md) | 多阶段或多 PR 依赖规划：写出带依赖图与验证箱的计划书后**停下不写代码**，等你批准再干 |
| | [`visual-parity.md`](./skills/cosmos-mode/playbooks/visual-parity.md) | 像素级 UI 迁移：先冻基准截图，再按组件迁移直到图片像素 diff 为零 |
| **排障与调优** | [`bug-fix.md`](./skills/cosmos-mode/playbooks/bug-fix.md) | 科学修 Bug：真实表面先复现 → 二分定位根因 → 失败测试在前、修复提交在后 |
| | [`investigation.md`](./skills/cosmos-mode/playbooks/investigation.md) | 纯只读排障调查：定出清晰因果结论，不动任何业务代码（口令：“先别改代码，查清楚为什么”） |
| | [`runtime-forensics.md`](./skills/cosmos-mode/playbooks/runtime-forensics.md) | 活进程取证：对正在跑的进程抓 CPU / 堆内存 / CDP trace 定位热点与泄漏 |
| | [`trace-forensics.md`](./skills/cosmos-mode/playbooks/trace-forensics.md) | 离线包取证：直接解析已导出的 `.cpuprofile` / `heapsnapshot` / `.json.gz` 定位根因 |
| | [`perf-issue.md`](./skills/cosmos-mode/playbooks/perf-issue.md) | 定点性能优化：按“不做 → 缓存 → 少做 → 延后 → 并发 → 换廉价算法”顺序优化并用 trace 实测对比 |
| | [`hillclimb.md`](./skills/cosmos-mode/playbooks/hillclimb.md) | 围绕固定指标做多轮自动化爬坡（只保留真实超越噪声且不破回归门禁的提交并记 `decision.tsv`） |
| **PR 与交付** | [`pr.md`](./skills/cosmos-mode/playbooks/pr.md) | 中文 `/pr` 主体规范（支持默认开完 PR 即停，以及 `/pr merge` 安全门禁后直接合入） |
| | [`babysit.md`](./skills/cosmos-mode/playbooks/babysit.md) | 盯 PR 到可合并状态：支持 `check`（看一眼）、`threads-only`（只清评审）、`drive`（循环修检查/回复并停在审批前） |
| | [`shipping.md`](./skills/cosmos-mode/playbooks/shipping.md) | 栈式 PR 合入：逐个派未写该代码的独立验真器出 `PASS`，沿连续通过区间自底向上合入并重定基底 |
| | [`autopilot-stack.md`](./skills/cosmos-mode/playbooks/autopilot-stack.md) | 无人值守维护一条堆叠 PR 队列：修冲突/线程/CI 并通过验证，但停在合入审批前 |
| | [`autopilot-full.md`](./skills/cosmos-mode/playbooks/autopilot-full.md) | 全自动端到端队列推进（显式授权队列内全自动验真与合入，非队列 PR 仍只到 merge-ready） |
| **会话、Skill 与清理** | [`autonomous-run.md`](./skills/cosmos-mode/playbooks/autonomous-run.md) | 长程自动闭环模式：先立可自动判真假退出条件，迭代推进直至达标（口令：“不要停，跑到测试全绿”） |
| | [`session-pickup.md`](./skills/cosmos-mode/playbooks/session-pickup.md) | 断点续跑：从本工作区历史会话、branch 或 `TASKS.md` 接上进度，不重跑已做过的工作 |
| | [`pause-safely.md`](./skills/cosmos-mode/playbooks/pause-safely.md) | 安全暂停长任务并留下可恢复断点状态（口令：“pause safely”） |
| | [`worktree-cleanup.md`](./skills/cosmos-mode/playbooks/worktree-cleanup.md) | 安全清理本地多余 git worktree 与模拟器缓存（只删已合入且无未提交改动的，高危先暂停确认） |
| | [`authoring-a-skill.md`](./skills/cosmos-mode/playbooks/authoring-a-skill.md) | 编写或修改仓库内的 Skill 并跑通 `validate-skills.py` 与结构化测试 |
| | [`eval.md`](./skills/cosmos-mode/playbooks/eval.md) | 盲评消融实验指南（3 组独立干净复现 + 异厂商盲评打分 + 防泄漏审计，专用于证明流程改动的真实收益） |

---

## 七、多模型角色路由与自定义改法

实际路由逻辑由 [`scripts/cosmos-models.py`](./scripts/cosmos-models.py) 在运行时动态解析 `~/.cosmos/models.toml`，并结合本机 Magpie / Cindy 可用模型目录和合法推理档位表自动对齐。

### 1. 5 大角色分类与默认自动推导规则

| 角色类别 | 源码集合 & 包含角色 | 默认选模型规则 | 适用场景 |
| --- | --- | --- | --- |
| **深度编码与判断类** | `DEEP_ROLES`：`feature`、`refactoring`、`bug-fix`、`perf-issue`、`hillclimb`、`judgment` | 取 `use[0]`（未配置回退主会话模型） | `/cosmos-mode` 主力开发、重构、排障、性能与收敛任务 |
| **轻量高并发类** | `FAST_ROLES`：`swarm_workers`、`recall_miners`、`eval_dispatcher`、`fast` | 取 `fast`（未单独写则回退 `use[-1]`） | `/swarm` 大批量并发 Worker、`/recall` 挖掘、`/eval` 调度 |
| **多模型并行面板类** | `PANEL_ROLES`：`arena_runners`、`interrogate_reviewers` | 从 `use` 自动选最多 **3 个不同厂商**模型（不足 3 厂商再用剩余池补齐，单模型时复制凑对） | `/arena` 多模型背靠背写方案对比、交叉质询 |
| **异厂商审校 / 裁判类** | `REVIEWER_ROLES` / `JUDGE_ROLES`：`reviewer`、`cross_judge`、`trail_reviewer`、`ablation_judge` | 剥离 `codex/`、`zcode/`、`opencode-go/` 等代理前缀后排除**主会话厂商**；`reviewer` 取第 1 个异厂商模型，`cross_judge` 返回全部异厂商候选（无异厂商时回退 `use[0]`） | `/cosmos-mode` 独立只读审校、`/arena` 与 `/prd` 盲评裁判 |
| **独立顾问类** | `ADVISOR_ROLES`：`advisor` | **同时排除主会话厂商和 `reviewer` 厂商**（若 `use` 只有 ≤2 个厂商，则回退只排除主会话厂商） | `prd-drive`、`feature` 等常驻只读架构/方案顾问（`use` 含 ≥3 厂商时实现三方异厂商隔离） |

两件高频注意事项：

1. **常规命令不切换模型**：日常主对话以及 [`/pr`](./skills/pr/SKILL.md)、[`/unslop`](./skills/unslop/SKILL.md)、[`/how`](./skills/how/SKILL.md)、[`/why`](./skills/why/SKILL.md)、[`/tdd`](./skills/tdd/SKILL.md) 等直接执行类技能都**留在当前主会话模型**执行，不会自动切换到 `fast`。
2. **默认全走全局 `budget = "highest"`**：上面所有角色默认使用各自模型在 Magpie / Cindy 中支持的最高推理档位（自动向对应模型的合法档位列表对齐）；`FAST_ROLES` 默认只切模型不降档，如需为某角色省成本或提速，请用 `[role_efforts]` 或 `[roles.<role>].effort` 单独降档。

### 2. 直接编辑 `~/.cosmos/models.toml`（改完即生效，无需重装）

修改个人机器上的 `~/.cosmos/models.toml` 后立即生效，**无需重新运行 `install.sh` / `install.ps1`**，且脚本升级覆盖技能时也会保留你的 `~/.cosmos/models.toml`。

- **模型优先级**：`[roles]` / `[roles.<role>].model` 显式指定 > 上表自动推导（支持 `vendor/model` 完整名或简短名，自动匹配目录）。
- **推理档位优先级**：`[role_efforts]` > `[roles.<role>].effort` > 全局 `budget`。

完整自定义示例（按需保留你想改的段落即可）：

```toml
# 1. 全局默认推理档位：highest | low | medium | high | xhigh | max | ultra
budget = "highest"

# 2. 主力模型池（顺序即优先级；尽量放来自 ≥3 个不同厂商的模型以激活三方隔离）
use = [
  "codex/gpt-6.2-astra",
  "zcode/GLM-5.4",
  "opencode-go/gemini-4-argon",
  "opencode-go/deepseek-v4-pro",
]

# 3. 仅轻量高并发类（swarm_workers / recall_miners / eval_dispatcher / fast）使用的快模型
fast = "zcode/GLM-5.3-Flash"
magpie_judge_bridge = true

# 4. [可选] 按角色覆盖模型（支持单模型字符串，或给 arena_runners / cross_judge 写数组）
[roles]
reviewer = "zcode/GLM-5.4"
arena_runners = ["codex/gpt-6.2-astra", "zcode/GLM-5.4", "opencode-go/gemini-4-argon"]

# 5. [可选] 对单个角色精细指定 Cindy 执行引擎、provider_id、model、effort 与 fast
[roles.advisor]
agent = "acp"                     # 仅允许 claude-code | codex | pi | acp
provider_id = "acp-plugin:example"
model = "opencode-go/gemini-4-argon"
effort = "medium"
fast = false

# 6. [可选] 只调整个别角色的推理档位（未写明的继续沿用全局 budget）
[role_efforts]
swarm_workers = "low"
cross_judge = "high"

# 7. [可选] Cindy 引擎按模型前缀路由（用户规则优先于内置默认值）
[cindy.engines]
"opencode-go/*" = "acp"
"zcode/*" = "claude-code"

# 8. [可选] Cindy ACP / 插件模型绑定 provider_id（支持通配符）
[cindy.providers]
"opencode-go/gemini-*" = "acp-plugin:example"

# 9. [可选] 显式声明某模型在 Cindy 下的合法 effort 档位（防止 highest 选到运行时不支持的档位）
[cindy.efforts]
"opencode-go/gemini-*" = ["low", "medium", "high"]
```

### 3. 命令行修改、恢复默认与实时验收

如果你不想手改 TOML，也可以通过 [`/setup-cosmos`](./skills/setup-cosmos/SKILL.md) 交互式向导，或直接调用 `cosmos-models.py` 修改与验收：

```bash
# 查看本机 Magpie / Cindy 自动发现到的所有可用模型及支持的 effort
python3 ~/.cosmos/cosmos-models.py discover

# 按命令行快速修改（每次只更新你传入的项，其余配置原样保留）
python3 ~/.cosmos/cosmos-models.py set \
  --budget high \
  --fast "zcode/GLM-5.3-Flash" \
  --role reviewer="zcode/GLM-5.4" \
  --role-effort swarm_workers=low

# 取消单个角色的覆盖，恢复自动推导（传入 key=default 即可）
python3 ~/.cosmos/cosmos-models.py set \
  --role reviewer=default \
  --role-effort swarm_workers=default

# 实时预览某主模型下全部角色的最终路由（含 vendor、effort、Cindy agent/provider_id）
python3 ~/.cosmos/cosmos-models.py status --harness cindy --parent-model codex/gpt-6.2-astra

# 单独检查某一个角色（如 advisor / reviewer / swarm_workers）的完整 JSON 调度参数
python3 ~/.cosmos/cosmos-models.py resolve --role advisor --harness cindy --parent-model codex/gpt-6.2-astra --json
```

---

## 八、六工具共享与防重复机制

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

## 九、仓内自检与延伸文档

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
