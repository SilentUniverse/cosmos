---
name: prd
description: "Grill requirements, draft PRD.md and TechStack.md at project root, cross-verify with an independent vendor advisor model, revise, and stop for confirmation before coding. Use for /prd on 0-to-1 new projects or very large standalone features (skip for routine existing-repo changes)."
disable-model-invocation: true
---

# PRD & TechStack Authoring (`/prd`)

**Scope boundary:** Use **only** for **0-to-1 new projects** or **very large standalone features/subsystems**. If the caller wants a routine feature, bug fix, or refactor inside an existing codebase, stop immediately and tell them `/prd` is unnecessary — route them to `/cosmos-mode` (`feature`, `bug-fix`, or `refactoring`) instead.

## Stage 1 — Light Grounding, Intent Restatement & Decision-Tree Grill

1. **Read named inputs & probe lightly**: Read any user-provided briefs, links, or existing project files. If the repo already has code/configs, run cheap read-only searches so you never ask facts the repo answers directly. On an empty 0-to-1 directory, skip code scanning.
2. **Restate intent & check for X-Y / narrower MVP**: In Chinese, restate the user's true goal and problem in 2–4 plain sentences. Call out potential X-Y problems or simpler MVP wedges upfront.
3. **Focused interview (1–2 rounds max)**: Use the active harness question tool (`ask_question` / `AskUserQuestion` per [`../../docs/harnesses.md`](../../docs/harnesses.md)) or concise numbered choices. Ask **only** consequential fork questions (product scope, user flow, public contracts, irreversible tech stack/data choices, cost/auth boundaries, and explicit non-goals), giving concrete options and a recommended answer per question.
4. **Intent gate**: Do not draft `PRD.md` / `TechStack.md` or write any code until the user confirms the restated intent and core forks.

## Stage 2 — Draft `PRD.md` & `TechStack.md` at Project Root

1. Write `PRD.md` at the project root: goal, target users & primary flows, section-ordered functional requirements with verifiable acceptance checks, non-goals, and confirmed assumptions.
2. Write `TechStack.md` at the project root: chosen stack & rationale, directory layout, core data structures / API contracts, build/test/verification gates, and failure modes. Build only what requirements justify — zero speculative abstraction layers.
3. **Planning write boundary**: Only `PRD.md`, `TechStack.md`, and short-lived in-project review scratch files (deleted after Stage 4) may be written here. Never write product code or tests during `/prd`.

## Stage 3 — Cross-Vendor Advisor Review

Resolve the independent `advisor` model dynamically (defaults to `budget = "highest"` in `~/.cosmos/models.toml`, overridable under `[roles.advisor]` / `[role_efforts]`):

```bash
python3 ~/.cosmos/cosmos-models.py resolve --role advisor --json
```

Dispatch per active harness (`../../docs/harnesses.md`):
- **Cindy (Orca MCP)**: Ensure active team (`start_team`), reuse `list_workers` `label=advisor` or call `create_worker` (`agent` ∈ `{"claude-code", "codex", "pi", "acp"}`, project root `working_dir`, no `new_worktree`), send both drafts via `send_to_worker` and wait for auto-report (never poll).
- **Codex / DSH**: Spawn a read-only cross-vendor subagent with the resolved `model` and `effort`.
- **Single-vendor hosts (standalone Claude Code / ZCode / AGY)**: Write a temporary prompt file inside project scratch and run `python3 ~/.cosmos/cosmos-models.py judge --role advisor --prompt-file <file>`, then delete the temp file.

Ask `advisor` strictly to audit 4 things (no code writing, no scope expansion):
1. Missing requirements, edge cases, failure/recovery paths, or implicit assumptions.
2. Contradictions between `PRD.md` and `TechStack.md` (data shapes, APIs, auth, constraints).
3. Unverifiable or ambiguous acceptance criteria.
4. Speculative abstractions or over-engineering violating simplicity.

## Stage 4 — Revise & Hard Stop Before Execution

1. Address every valid `advisor` finding in `PRD.md` and `TechStack.md` (note a concise reason for any rejected suggestion).
2. Report: root paths of `PRD.md` and `TechStack.md`, which model performed cross-verification, key gaps/contradictions fixed, and any remaining user decisions.
3. **Hard stop**: Stop cleanly for explicit user approval. Once confirmed, run `/cosmos-mode prd-drive` to implement `PRD.md` + `TechStack.md` item by item via `TASKS.md`.
