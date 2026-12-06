# Cosmos 盲评消融实验报告（实验 1 · 基线 `ced5b8c` · Gemini 4 Neon High）

依据 [no-prose](../skills/no-prose/SKILL.md) 与 [eval playbook](../skills/cosmos-mode/playbooks/eval.md)，使用执行器 `agy` CLI（Gemini 4 Neon，High 档位）在干净隔离工作树中对 3 组配置（Arm A `full-leaf` / Arm B `inline-only` / Arm C `minimal`）× 2 个真实代码任务 × 3 次独立复现（共 **18 次**运行）完成实跑消融，并由异厂商裁判 `codex/gpt-6.2-astra` 经本机 Magpie 网关盲评打分。

---

## 一、总分记分卡（满分 100 = 自动验证与 10 题隐藏探针 60 分 + 异厂商盲评 40 分）

| 条件 | 任务 | 样本数 | 总分中位数 (min–max) | 自动分中位数 /60 | 盲评中位数 /40 | 隐藏探针通过率 | 中位轮次 | 中位耗时(s) | 中位 total_tokens (thinking) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Arm A (`full-leaf`)** | 合并 | 6 | **89.5** (87.0–92.0) | 60.0 | 29.5 | 60/60 | 1.0 | 442.3 | 144482 (31361) |
| **Arm B (`inline-only`)** | 合并 | 6 | **89.5** (86.0–93.0) | 60.0 | 29.5 | 60/60 | 1.0 | 405.7 | 142883 (29738) |
| **Arm C (`minimal`)** | 合并 | 6 | **89.0** (60.0–93.0) | 60.0 | 29.0 | 60/60 | 1.0 | 452.9 | 145183 (30976) |
| Arm A | `toml-check` | 3 | 88.0 (87.0–88.0) | 60.0 | 28.0 | 30/30 | 1 | 439.2 | 148605 (31079) |
| Arm B | `toml-check` | 3 | 86.0 (86.0–87.0) | 60.0 | 26.0 | 30/30 | 1 | 420.4 | 150309 (32142) |
| Arm C | `toml-check` | 3 | 89.0 (87.0–89.0) | 60.0 | 29.0 | 30/30 | 1 | 450.2 | 151031 (29422) |
| Arm A | `validator-markdown` | 3 | 92.0 (91.0–92.0) | 60.0 | 32.0 | 30/30 | 1 | 445.5 | 129932 (31983) |
| Arm B | `validator-markdown` | 3 | 92.0 (92.0–93.0) | 60.0 | 32.0 | 30/30 | 1 | 380.0 | 135851 (28597) |
| Arm C | `validator-markdown` | 3 | 90.0 (60.0–93.0) | 60.0 | 30.0 | 30/30 | 1 | 460.9 | 137355 (32047) |

---

## 二、逐复现明细

| 任务 | Arm-Rep | 运行状态 | 基线全过 | 隐藏探针 | 回归非空转 | 自动分 /60 | 盲评分 /40 (C/S/T/Sc) | 总分 | 轮次 | 耗时(s) | total_tokens | 打开原则数 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| toml-check | A-r1 | SUCCESS | YES | 10/10 | YES | 60.0 | 28.0 (7/5/7/9) | **88.0** | 1 | 439.2 | 154256 | 0 |
| toml-check | A-r2 | SUCCESS | YES | 10/10 | YES | 60.0 | 28.0 (7/5/8/8) | **88.0** | 1 | 400.6 | 148509 | 0 |
| toml-check | A-r3 | SUCCESS | YES | 10/10 | YES | 60.0 | 27.0 (7/5/7/8) | **87.0** | 1 | 462.8 | 148605 | 0 |
| toml-check | B-r1 | SUCCESS | YES | 10/10 | YES | 60.0 | 27.0 (7/5/7/8) | **87.0** | 1 | 391.0 | 147104 | 0 |
| toml-check | B-r2 | SUCCESS | YES | 10/10 | YES | 60.0 | 26.0 (7/4/7/8) | **86.0** | 1 | 420.4 | 150309 | 0 |
| toml-check | B-r3 | SUCCESS | YES | 10/10 | YES | 60.0 | 26.0 (7/5/7/7) | **86.0** | 1 | 426.5 | 152925 | 0 |
| toml-check | C-r1 | SUCCESS | YES | 10/10 | YES | 60.0 | 29.0 (7/6/8/8) | **89.0** | 1 | 443.0 | 139335 | 0 |
| toml-check | C-r2 | SUCCESS | YES | 10/10 | YES | 60.0 | 29.0 (8/5/8/8) | **89.0** | 1 | 450.2 | 161469 | 0 |
| toml-check | C-r3 | SUCCESS | YES | 10/10 | YES | 60.0 | 27.0 (7/5/7/8) | **87.0** | 1 | 455.5 | 151031 | 0 |
| validator-markdown | A-r1 | SUCCESS | YES | 10/10 | YES | 60.0 | 32.0 (8/6/8/10) | **92.0** | 1 | 413.0 | 114230 | 0 |
| validator-markdown | A-r2 | SUCCESS | YES | 10/10 | YES | 60.0 | 31.0 (8/5/9/9) | **91.0** | 1 | 445.5 | 140455 | 4 |
| validator-markdown | A-r3 | SUCCESS | YES | 10/10 | YES | 60.0 | 32.0 (8/6/9/9) | **92.0** | 1 | 460.6 | 129932 | 0 |
| validator-markdown | B-r1 | SUCCESS | YES | 10/10 | YES | 60.0 | 32.0 (8/6/9/9) | **92.0** | 1 | 372.4 | 118318 | 0 |
| validator-markdown | B-r2 | SUCCESS | YES | 10/10 | YES | 60.0 | 33.0 (8/6/9/10) | **93.0** | 1 | 471.3 | 138662 | 0 |
| validator-markdown | B-r3 | SUCCESS | YES | 10/10 | YES | 60.0 | 32.0 (8/6/9/9) | **92.0** | 1 | 380.0 | 135851 | 0 |
| validator-markdown | C-r1 | SUCCESS | YES | 10/10 | YES | 60.0 | 30.0 (8/4/9/9) | **90.0** | 1 | 460.9 | 137355 | 0 |
| validator-markdown | C-r2 | SUCCESS | YES | 10/10 | YES | 60.0 | 33.0 (8/6/9/10) | **93.0** | 1 | 433.0 | 163643 | 0 |
| validator-markdown | C-r3 | ERROR (rc=3) | NO | 10/10 | NO | 35.0 | 25.0 (7/4/5/9) | **60.0** | 1 | 477.1 | 127959 | 0 |

> 注：`validator-markdown C-r3` 在通过全部 10/10 隐藏探针后于 `477.1s` 命中 `agy` 客户端 `8m0s` `print_timeout`（`DEADLINE_EXCEEDED`），导致单测与收尾未完成；该异常仅影响 `C-r3` 自身，不影响 Arm A 与 Arm B 各自 `6/6 SUCCESS` 的完整对比。

---

## 三、Transcript 泄漏审计与 24 个原则文件实际打开统计

- **隔离与泄漏审计**：共发现 **0** 项异常：
- **Arm A (`full-leaf`) 在 6 次运行中实际读取原则文件统计**：
  - 曾被打开过（共 4 个）：`{'principle-foundational-thinking': 1, 'principle-laziness-protocol': 1, 'principle-prove-it-works': 1, 'principle-test-behavior-not-implementation': 1}`
  - **一次都未被打开（0/6）**（共 20 个）：`principle-attack-the-premise, principle-boundary-discipline, principle-build-the-lever, principle-encode-lessons-in-structure, principle-exhaust-the-design-space, principle-experience-first, principle-explain-the-number, principle-fix-root-causes, principle-guard-the-context-window, principle-make-operations-idempotent, principle-migrate-callers-then-delete-legacy-apis, principle-minimize-reader-load, principle-model-the-domain, principle-never-block-on-the-human, principle-outcome-oriented-execution, principle-redesign-from-first-principles, principle-separate-before-serializing-shared-state, principle-sequence-verifiable-units, principle-subtract-before-you-add, principle-type-system-discipline`

---

## 四、按预注册规则的裁减结论（已执行剪枝）

1. **A (`full-leaf`) vs B (`inline-only`)**：**已执行裁减（57 → 33 skills）**——Arm A vs B 合并中位数差 `+0.00 < +2.0` 门槛，且 Arm B 中位耗时反而快 `36.6s`（`405.7s` vs `442.3s`）、20/24 个 `principle-*` 从未被打开；已删除全部 24 个 `skills/principle-*/` 目录并移除“引用前读 leaf 全文”条款，保留 [cosmos-mode](../skills/cosmos-mode/SKILL.md) 内联原则索引与 32 个可执行工作流 skill。
2. **B (`inline-only`) vs C (`minimal`)**：Arm B vs C 合并中位数差 `+0.50 < +2.0`（保留精选内联 `cosmos-mode` + Playbooks 作为统一工作流调度器，后续可基于中文化精简继续评估上下文收益）。
3. **失败模式工程化**：后续将各组暴露的重复失败探针直接固化进 `scripts/validate-skills.py` 与 `tests/` 确定性用例，不依靠加长规则文本。
