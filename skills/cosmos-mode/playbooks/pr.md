### PR

在除纯只读之外的任务收尾，或用户显式运行 `/pr` / 要求提交 PR 时触发。

1. **分支与提交整理**：在功能分支或隔离 worktree 上操作（严禁向 `main` / `master` 直接推送或强推）。若当前来自 `prd-drive`，仅在用户手动触发时才推送分支并提交 PR。把历史整理成小而清晰、可独立合入的 commit，提交前对 diff 运行 **unslop** 与 **no-comments**，确认相关测试与校验已通过。
2. **PR 标题（中文）**：使用 `type(scope): 中文简述`（例如 `feat(models): 支持按角色配置 effort 与 Cindy 适配`；保留关键符号或模块名原文）。
3. **PR 正文（中文，≤ 40 行）**：按以下顺序写一份一分钟速览（空章节略去；保留代码标识符、路径、命令与原始验证输出）：
   - `## 变更背景`
   - `## 改动内容`
   - `## 影响范围`
   - `## 方案权衡`（仅写评审人可能追问的被否决方案）
   - `## 爆炸半径`
   - `## 验证证据`
4. **发布与默认边界**：基于依赖分支用 `--base` 堆叠。推送分支后通过 `gh pr create`（不传 `--draft`）或当前托管平台对应工具直接创建正式 PR。**默认创建完 PR 即停止，不会自动启动 `babysit` 或合并。**
5. **直接合入模式（仅用户显式指令 `/pr merge` / `/pr 并合入` / `/pr 合入 [#<pr>]` 时触发）**：
   - **定位或创建 PR**：指定了 PR 编号则直接定位该 PR；未指定时，若当前功能分支尚无打开的 PR 则先执行步骤 1–4 创建，已有则直接复用。
   - **合入前安全门禁**（任一项不满足立即停止并汇报阻塞原因，严禁 `--admin` 绕过或强行合入）：
     - 若为当前分支改动，确认本地测试/校验已通过且工作区无未提交脏改动；
     - 运行 `gh pr view <pr> --json state,isDraft,mergeable,mergeStateStatus,reviewDecision,statusCheckRollup,baseRefName,headRefName` 检查实时状态；
     - 必须满足：`state == "OPEN"`、`isDraft == false`、`mergeable != "CONFLICTING"`、`mergeStateStatus` 不为 `DIRTY` / `BLOCKED`、`reviewDecision != "CHANGES_REQUESTED"`，且 `statusCheckRollup` 中无失败或进行中的检查（仓库未配置 CI 检查即列表为空时允许合入）。
   - **执行合入**：默认执行 `gh pr merge <pr> --squash --delete-branch`（若用户显式指定 `--merge` 或 `--rebase` 则按对应策略执行）。
   - **回读验真与同步主干**：执行 `gh pr view <pr> --json state,mergedAt,baseRefName,mergeCommit` 确认状态为 `MERGED` 且 `mergedAt` 非空（绝不仅凭 `merge` 退出码 0 宣称合入成功）；非 worktree 冲突场景下切回目标基线分支并运行 `git pull --ff-only` 同步最新主干，报告 PR 链接、合入 commit SHA 与分支清理结果。
