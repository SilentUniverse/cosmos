---
name: arena
description: "Spawn N parallel candidates at the same task, pick a base, graft the strongest parts of the losers into it. Use for /arena, 'arena this', 'throw it in the arena', or when one attempt at a non-trivial artifact would lock in the wrong shape."
disable-model-invocation: true
---

# Arena

Open a todolist with one entry per phase (Frame, Fan out, Cross-judge, Pick, Graft, Verify) before launching anything.

## Phase A: Frame

Every candidate gets the same prompt, so the prompt is the contract.

1. State the artifact each candidate is producing.
2. Derive the rubric, 3-6 concrete gradeable criteria for what success looks like on *this* task. It is the picker's tool in Phase D. Candidates only see the task.
3. Resolve the candidate runners via `python3 ~/.cosmos/cosmos-models.py resolve --role arena_runners --json` (configured in `~/.cosmos/models.toml` `use` list or `[roles].arena_runners`). An `auto` or `inherit-parent` entry runs on the parent model (omit `model`). In Cindy, fan out across each target's returned `engine` (`codex`, `claude-code`, `pi`) and `model`; in Magpie-backed Codex/DSH, pass each target's `model` and snapped `effort`; in single-vendor hosts, spawn at least two independent native subagents (and note `same-vendor runners` if native subagents cannot switch vendors). Spawn more for multiple design directions, and repeat one model when the work is generation-bound rather than judgment-sensitive.
4. Give each candidate its own output location (a git worktree where possible, otherwise `/tmp/arena-<slug>/candidate-<n>/`), per the **separate-before-serializing-shared-state** principle skill.

## Phase B: Fan out

Spawn all N subagents in one message using background execution (`../../docs/harnesses.md`), each with the task, the path to the shared grounding, its own output path, and instructions to produce the artifact and a short rationale naming the alternatives it considered and what it rejected.

If a candidate produces no output, proceed with N-1 and note the dropout.

## Phase C: Cross-judge

After all Phase B candidates complete, resolve one cross-vendor readonly judge via `python3 ~/.cosmos/cosmos-models.py resolve --role cross_judge --json` (which automatically selects a model from `~/.cosmos/models.toml` whose underlying vendor differs from the parent session's vendor).
- If the active harness natively spawns that cross-vendor target (e.g. Cindy multi-engine or Magpie-backed Codex/DSH), spawn the readonly judge subagent directly.
- If the resolver returns `dispatch: "magpie-gateway-judge"` (single-vendor hosts such as standalone Claude Code or AGY with `magpie_judge_bridge = true`), write the sanitized candidate outputs + rubric to a scratch file and run `python3 ~/.cosmos/cosmos-models.py judge --prompt-file <scratch_file>` so a real cross-vendor model scores the candidates blindly over the local Magpie gateway.
- Otherwise fall back to a fresh isolated native subagent and record `degraded: same-vendor judge`. While you read in Phase D, the judge scores each candidate by path label on each rubric criterion and recommends a base.

## Phase D: Pick a base

Read every candidate end to end before picking. Score each against the rubric criterion by criterion, not on holistic feel, and compare with the cross-judge when Phase C ran one. Agreement on the base confirms the pick. Disagreement means one of you is biased or the rubric was ambiguous. Read both rationales before deciding.

Pick the base a future maintainer can extend most easily without breaking invariants. When two feel tied, prefer the cleaner boundary or smaller API, per the Laziness Protocol.

## Phase E: Graft

Walk each losing candidate once more for what is worth porting into the base, usually one or two things per candidate, not most of it. Fold each graft in by hand, per the **redesign-from-first-principles** principle skill, so the result stays coherent under one mental model. Don't paste mechanically.

If the candidates converge on one shape, that is strong agreement. Note it and ship the consensus shape. No graft is needed. If they wildly diverge, Phase A was under-specified. Reframe and re-run rather than averaging the divergence.

## Phase F: Verify

Verify the synthesized artifact like any other output, per the **prove-it-works** principle skill. If verification finds a problem the arena missed, either Phase A was wrong (re-frame and re-run) or a candidate caught it and you missed the graft (go back to Phase E). Don't paper over it.

## Outputs

One synthesized artifact, with a short synthesis note alongside naming the base and why, the cross-judge's verdict or that Phase C skipped the judge, each graft with its source candidate, what was rejected and why, any convergence or dropouts, and the verification result.
