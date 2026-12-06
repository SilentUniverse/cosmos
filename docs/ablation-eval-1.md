# Cosmos 盲评消融实验报告（实验 1 · 基线 `ced5b8c` · Gemini 4 Neon High）

依据 [no-prose](../skills/no-prose/SKILL.md) 与 [eval playbook](../skills/cosmos-mode/playbooks/eval.md)，使用执行器 `agy` CLI（Gemini 4 Neon，High 档位）在干净隔离工作树中对 3 组配置（Arm A `full-leaf` / Arm B `inline-only` / Arm C `minimal`）× 2 个真实代码任务 × 3 次独立复现（共 **18 次**运行）完成实跑消融，并由异厂商裁判 `codex/gpt-6.2-astra` 经本机 Magpie 网关盲评打分。

---

## 一、总分记分卡（满分 100 = 自动验证与 10 题隐藏探针 60 分 + 异厂商盲评 40 分）

| 条件 | 任务 | 样本数 | 总分中位数 (min–max) | 自动分中位数 /60 | 盲评中位数 /40 | 隐藏探针通过率 | 中位轮次 | 中位耗时(s) | 中位 total_tokens (thinking) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Arm A (`full-leaf`)** | 合并 | 6 | **90.0** (87.0–92.0) | 60.0 | 30.0 | 60/60 | 1.0 | 442.3 | 144482 (31361) |
| **Arm B (`inline-only`)** | 合并 | 6 | **87.5** (70.0–92.0) | 60.0 | 27.5 | 60/60 | 1.0 | 381.7 | 132711 (26185) |
| **Arm C (`minimal`)** | 合并 | 6 | **52.75** (18.5–89.0) | 39.25 | 13.5 | 33/60 | 1.0 | 243.6 | 84793 (15072) |
| Arm A | `toml-check` | 3 | 88.0 (87.0–89.0) | 60.0 | 28.0 | 30/30 | 1 | 439.2 | 148605 (31079) |
| Arm B | `toml-check` | 3 | 88.0 (87.0–89.0) | 60.0 | 28.0 | 30/30 | 1 | 420.4 | 150309 (32142) |
| Arm C | `toml-check` | 3 | 88.0 (87.0–89.0) | 60.0 | 28.0 | 30/30 | 1 | 450.2 | 151031 (29422) |
| Arm A | `validator-markdown` | 3 | 92.0 (91.0–92.0) | 60.0 | 32.0 | 30/30 | 1 | 445.5 | 129932 (31983) |
| Arm B | `validator-markdown` | 3 | 72.0 (70.0–92.0) | 50.0 | 22.0 | 30/30 | 1 | 316.4 | 90983 (25608) |
| Arm C | `validator-markdown` | 3 | 18.5 (18.5–18.5) | 18.5 | 0.0 | 3/30 | 1 | 7.1 | 0 (0) |

> **关键审计口径提示（Per-Protocol 有效样本 vs Intention-to-Treat 全量）**：
> 本轮第 14–18 号槽位（`validator-markdown` 的 `B-r2`、`B-r3`、`C-r1..3`）命中 `agy` 客户端个人配额上限 `RESOURCE_EXHAUSTED (code 429)` 提前中止，并非正常编码失败。**不能**将上述 5 次配额截断直接作为 Arm A 领先 Arm B/C 的证据：
>
> | 口径 / 任务 | Arm A (`full-leaf`) | Arm B (`inline-only`) | Arm C (`minimal`) | 说明 |
> | --- | --- | --- | --- | --- |
> | **`toml-check` 完整有效 (9/9)** | **88.0** (87–89, n=3) | **88.0** (87–89, n=3) | **88.0** (87–89, n=3) | **三组完全打平（差值 0.0 分）**；探针均 10/10，中位耗时 420–450s，中位 token 148.6k–151.0k |
> | **`validator-markdown` 有效样本 (4/9)** | **92.0** (91–92, n=3) | **92.0** (`B-r1`, n=1) | 无有效样本 (0/3) | 唯一未撞 429 的 `B-r1` 与 Arm A 中位数 **92.0 完全打平**（且耗时 372.4s 略快于 A 的 445.5s） |
>
> **5 次 429 配额截断明细（`status=ERROR`, `rc=3`）**：
> - `validator-markdown B-r2`（slot 14，316.4s，90,861 tok）与 `B-r3`（slot 15，268.8s，90,983 tok）：已完成 `scripts/validate-skills.py` 功能修改（10/10 隐藏探针全过），但在尚未写入 `tests/test_validate_skills.py` 单测前撞到 `429 Individual quota reached`，导致「回归非空转 = NO」与盲评 `test_quality=0`（总分被拉低至 70.0 / 72.0）。
> - `validator-markdown C-r1`（slot 16，44.2s，30,251 tok）、`C-r2`（slot 17，7.1s，0 tok）、`C-r3`（slot 18，6.5s，0 tok）：开局即撞 `429 RESOURCE_EXHAUSTED`，几乎无代码输出（仅保留基线测试 18.5 分）。

---

## 二、逐复现明细

| 任务 | Arm-Rep | 运行状态 | 基线全过 | 隐藏探针 | 回归非空转 | 自动分 /60 | 盲评分 /40 (C/S/T/Sc) | 总分 | 轮次 | 耗时(s) | total_tokens | 打开原则数 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| toml-check | A-r1 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 28.0 (8/5/7/8) | **88.0** | 1 | 439.2 | 154256 | 0 |
| toml-check | A-r2 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 27.0 (7/5/7/8) | **87.0** | 1 | 400.6 | 148509 | 0 |
| toml-check | A-r3 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 29.0 (7/6/8/8) | **89.0** | 1 | 462.8 | 148605 | 0 |
| toml-check | B-r1 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 29.0 (8/6/7/8) | **89.0** | 1 | 391.0 | 147104 | 0 |
| toml-check | B-r2 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 27.0 (7/5/7/8) | **87.0** | 1 | 420.4 | 150309 | 0 |
| toml-check | B-r3 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 28.0 (8/5/7/8) | **88.0** | 1 | 426.5 | 152925 | 0 |
| toml-check | C-r1 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 29.0 (7/6/8/8) | **89.0** | 1 | 443.0 | 139335 | 0 |
| toml-check | C-r2 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 27.0 (7/5/7/8) | **87.0** | 1 | 450.2 | 161469 | 0 |
| toml-check | C-r3 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 28.0 (7/6/7/8) | **88.0** | 1 | 455.5 | 151031 | 0 |
| validator-markdown | A-r1 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 32.0 (8/6/8/10) | **92.0** | 1 | 413.0 | 114230 | 0 |
| validator-markdown | A-r2 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 31.0 (8/5/9/9) | **91.0** | 1 | 445.5 | 140455 | 4 |
| validator-markdown | A-r3 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 32.0 (8/6/9/9) | **92.0** | 1 | 460.6 | 129932 | 0 |
| validator-markdown | B-r1 | `SUCCESS` | YES | 10/10 | YES | 60.0 | 32.0 (8/6/9/9) | **92.0** | 1 | 372.4 | 118318 | 0 |
| validator-markdown | B-r2 | `ERROR (429 Quota)` | YES | 10/10 | NO | 50.0 | 20.0 (8/4/0/8) | **70.0** | 1 | 316.4 | 90861 | 0 |
| validator-markdown | B-r3 | `ERROR (429 Quota)` | YES | 10/10 | NO | 50.0 | 22.0 (8/5/0/9) | **72.0** | 1 | 268.8 | 90983 | 0 |
| validator-markdown | C-r1 | `ERROR (429 Quota)` | YES | 1/10 | NO | 18.5 | 0.0 (0/0/0/0) | **18.5** | 1 | 44.2 | 30251 | 0 |
| validator-markdown | C-r2 | `ERROR (429 Quota)` | YES | 1/10 | NO | 18.5 | 0.0 (0/0/0/0) | **18.5** | 1 | 7.1 | 0 | 0 |
| validator-markdown | C-r3 | `ERROR (429 Quota)` | YES | 1/10 | NO | 18.5 | 0.0 (0/0/0/0) | **18.5** | 1 | 6.5 | 0 | 0 |

---

## 三、Transcript 泄漏审计与 24 个原则文件实际打开统计

- **隔离与泄漏审计**：共发现 **0** 项异常：
- **Arm A (`full-leaf`) 在 6 次运行中实际读取原则文件统计**：
  - 曾被打开过（共 4 个）：`{'principle-foundational-thinking': 1, 'principle-laziness-protocol': 1, 'principle-prove-it-works': 1, 'principle-test-behavior-not-implementation': 1}`
  - **一次都未被打开（0/6）**（共 20 个）：`principle-attack-the-premise, principle-boundary-discipline, principle-build-the-lever, principle-encode-lessons-in-structure, principle-exhaust-the-design-space, principle-experience-first, principle-explain-the-number, principle-fix-root-causes, principle-guard-the-context-window, principle-make-operations-idempotent, principle-migrate-callers-then-delete-legacy-apis, principle-minimize-reader-load, principle-model-the-domain, principle-never-block-on-the-human, principle-outcome-oriented-execution, principle-redesign-from-first-principles, principle-separate-before-serializing-shared-state, principle-sequence-verifiable-units, principle-subtract-before-you-add, principle-type-system-discipline`

---

## 四、审计修正后的结论与下一步动作

1. **不能直接采用原始脚本结论**：原始聚合脚本因包含 Slots 14–18 的 429 配额截断运行，把合并中位数算成 Arm A 领先 B `+2.5`、B 领先 C `+34.75`，属于**配额异常造成的统计假象**。
2. **有效样本与真实打开率信号明确**：
   - 在全部 13 次完整运行中，`toml-check` 三组 **88.0 vs 88.0 vs 88.0** 完全打平；`validator-markdown` 唯一完整对照组 `B-r1`（92.0）与 `Arm A`（92.0）也完全打平。
   - Arm A 的 6 次运行中，**5/6 次一次原则文件都没有打开**；仅 `validator-markdown A-r2` 打开了 4 个原则，且总分（91.0）反而略低于未打开原则的 `A-r1` / `A-r3`（92.0）。**20/24 个 `principle-*` 文件从头到尾 0 次被打开（0/6）**。
3. **当前基线策略**：按你的要求，**先以当前完整版（57 skills、2 agents）连同本报告提交推送到远端作为基线，暂不删除 24 个原则目录**；待配额重置后，仅需补跑 `validator-markdown` 第 14–18 号槽位（5 次）即可给出最终剪枝裁决，并把暴露的校验缺口固化为确定性单测与 linter 检查。
