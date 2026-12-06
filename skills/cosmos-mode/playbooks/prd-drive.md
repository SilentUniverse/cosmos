### PRD drive

**Single lead implementer, serial commits per task on a feature branch, persistent read-only `advisor` + `reviewer`, hand off clean verified branch for manual PR submission.**

Use this playbook when implementing a structured `PRD.md` (plus `TechStack.md`, if present at root) for a new 0-to-1 project or very large standalone feature. If starting 0-to-1 without finalized documents yet, run `/prd` (`../../skills/prd/SKILL.md`) first to align requirements and cross-verify `PRD.md` + `TechStack.md`.

## Rules (Apply to Lead, `advisor`, and `reviewer`)

1. **Inspect before assuming**: Check existing code, types, and docs first; reuse existing modules rather than building new ones. If unavailable after inspection, record the assumption and chosen recommended option in `TASKS.md` and proceed — pause and ask only on irreversible high-risk actions (destructive schema/data migrations, billing/funds, auth/security policy changes, external production writes).
2. **Scope & simplicity**: Build only what `PRD.md` (and `TechStack.md`, when present) specifies. Add zero speculative abstraction layers, compatibility shims, v1/v2 legacy paths, dead code, or unrequested extension points (this constraint binds `advisor` and `reviewer` equally). Keep files modular (prefer < 1000 lines), keep comments concise (<= 1 line, only when explaining non-obvious *why*), and sync project `AGENTS.md` if stack or direction changes.
3. **Workspace hygiene**: Work strictly inside the active project root. Never create, modify, or delete files outside it; any temporary scratch file must stay inside the project, stay out of commits, and be deleted before commit.
4. **Errors & verification**: Never swallow errors with fallback hacks. Fix root causes, add traceable logs on critical paths, and if two systematic debugging rounds still lack a root cause, consult `advisor` or report insufficient information honestly — never claim an unverified fix. Run real checks after every change.
5. **Style**: Short declarative sentences, concrete verbs and nouns, verified facts only.

## Branch & Commit Discipline

1. **Feature branch only**: Before editing code, inspect `git branch --show-current`. If on `main` or `master` (unless the user explicitly authorized direct trunk commits), create and switch to a dedicated feature branch (e.g. `feat/<prd-slug>`). Never auto-push individual task commits or open PRs without manual user command.
2. **`TASKS.md` state machine**: At kickoff, decompose `PRD.md` in section order into `<prd-dir>/TASKS.md` with checkboxes (`- [ ] ...`). Resume from `TASKS.md` without skipping items.
3. **Serial implementation loop**: The lead agent implements every item top-to-bottom directly (no worktrees, no new branches per item, no parallel code-writing subagents). Per task order:
   - Implement + run tests/verification locally;
   - Send task item + `git diff` range for that item to `reviewer`;
   - Fix any findings and re-review in the same `reviewer` thread (max **5 rounds**; if still rejected after round 5, mark `- [!]` in `TASKS.md` with the unresolved defect);
   - Otherwise mark `- [x]` in `TASKS.md` and create a clean local `git commit` on the feature branch (do not push).
   - At major section boundaries or high context usage, leave `TASKS.md` + local commits clean so a fresh session can resume seamlessly via `playbooks/session-pickup.md`.

## Persistent Read-Only `advisor` & `reviewer`

Resolve both roles dynamically before spawning (default `budget = "highest"` across models, overridable per role in `~/.cosmos/models.toml` under `[roles]` / `[role_efforts]`):

```bash
python3 ~/.cosmos/cosmos-models.py resolve --role advisor --json
python3 ~/.cosmos/cosmos-models.py resolve --role reviewer --json
```

Dispatch per active harness (`../../../docs/harnesses.md`):
- **Cindy (Orca MCP)**: Ensure active team via `start_team`. Run `list_workers`: reuse existing `label=advisor` or `label=reviewer` if present; otherwise call `create_worker` once per role with `working_dir` = current project root (omit `new_worktree`), `agent` in `{"claude-code", "codex", "pi", "acp"}` (never `"claude"`), resolved `model` / `provider_id` / `effort`, `fast: false`. Both stay read-only and persistent. Use `send_to_worker` for follow-ups and wait for automatic replies (never poll).
- **Codex / DSH**: Spawn or resume a read-only cross-vendor subagent with the resolved `model` and `effort`.
- **Single-vendor hosts (standalone Claude Code / ZCode / AGY)**: Invoke `python3 ~/.cosmos/cosmos-models.py judge --role advisor --prompt-file <f>` or `--role reviewer --prompt-file <f>` via the local Magpie gateway (`f` inside project scratch and deleted after reading).

## `reviewer` & `advisor` Protocols

- **`reviewer` (every item)**: Provide task entry + exact `git diff` range (e.g. `git diff HEAD` or commit range). Demand full diff inspection specifically for PRD omissions, broken edge cases, or missing tests; **rejecting for "nice-to-have" enhancements is forbidden**.
- **`advisor` (strictly 4 checkpoints only)**:
  - **(a)** Right after writing `TASKS.md` and before coding: review decomposition and order.
  - **(b)** When an item fails `reviewer` a **2nd time**: consult on root cause before a 3rd edit.
  - **(c)** After **2 rounds** of debugging without finding root cause.
  - **(d)** After all `TASKS.md` items complete and before final report: final PRD audit.
  - Every `advisor` prompt is self-contained (goal, relevant `PRD.md` excerpt, diff/errors, eliminated hypotheses). `advisor` only judges (no code edits, no rejections, no scope growth). If overriding `advisor` judgment, record a one-line reason in the commit message.

## Delivery

After all items complete, run full-branch tests/checks, run `advisor` checkpoint `(d)`, output a item-by-item checklist against `PRD.md` / acceptance criteria + `advisor` final verdict + standalone list of all `[!]` items, and stop cleanly on the feature branch so the user can inspect and submit the PR manually (or explicitly run `/pr` / `playbooks/pr.md`).
