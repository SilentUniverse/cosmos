---
name: cosmos-help
description: Guides users through cosmos setup, /cosmos-mode, and picking the skill, playbook, or principle for a task across Codex, Claude Code, ZCode, Cindy, Deepseek Harness, and AGY. Type /cosmos-help with a question.
disable-model-invocation: true
---

# Cosmos help

Answer the user's question about cosmos, hand them a prompt they can send, and link the file the answer came from. For a help question, don't start the work. The user asked how, and a cosmos run spends real tokens, so let them send the prompt.

A message that asks for work, such as "use cosmos to fix this bug", is not a help question. Read [`cosmos-mode`](../cosmos-mode/SKILL.md) and do the work under it.

This file maps questions to the skills and guide pages that hold the answers. Those files own the details. Read the file you route to before you quote it, and trust it when it disagrees with this map. The links here point into the repository; when the user needs a public URL, use `https://github.com/SilentUniverse/cosmos/blob/main/` followed by its path.

## Find out what they need

Infer the need from the message and the conversation. A named situation, such as "which skill reviews a PR?", goes straight to its section. If the need is still unclear, ask one multiple-choice question with these options, then answer only the section they pick:

- Get set up
- Start a task with `/cosmos-mode`
- Pick a skill for a situation
- Fix a run that went wrong
- Make cosmos my own

Check the state that changes the answer, and mention it only when it does:

- No `~/.cosmos/models.toml` means `/setup-cosmos` hasn't run yet, so `cosmos-models.py` auto-selects from your live Magpie / Cindy / harness catalog.
- No `verify-*` skill or other app harness in the project means agents have no scripted way to drive the app. Mention `/create-verification-skill` when the question is about proving a change works.
- No formal verification skill in the project means no property is checked past what tests reach. Mention `/create-formal-verification-skill` when the question is about a race, an invariant, or another case tests rarely hit. When one exists and the code it covers changed after the commit it records as last in sync, mention `/maintain-formal-verification-skill` if the question touches that code.

When the model config is missing and it matters, ask whether the user wants to pick a model for each role and a reasoning budget now. It matters when the user is new, the question is about setup or cost, or the answer depends on which models run. Ask at most once per chat. If the need is also unclear, ask both questions together. Offer two choices:

- Now: give them `/setup-cosmos` to type, and answer their question too.
- Later: answer their question, and add one line saying every role keeps its default model until they run `/setup-cosmos`.

## Get set up

1. Run `./scripts/install.sh` (macOS/Linux) or `install.cmd` / `scripts/install.ps1` (Windows) from this repo to wire `~/.agents/skills/` (Codex, Cindy, ZCode, DSH), `~/.claude/skills/`, and AGY `~/.gemini/config/plugins/cosmos/`.
2. Run [`/setup-cosmos`](../setup-cosmos/SKILL.md) (or edit `~/.cosmos/models.toml`). It reads your live Magpie & Cindy catalogs, asks which models you want in `use` and `fast` plus a reasoning `budget`, and derives all role assignments automatically. Then it offers once each to generate a verification skill and a formal verification skill for the project, unless the project already has one.
3. Start a real task with `/cosmos-mode`, a goal, and a check that can pass or fail.

Installing changes nothing until the user invokes a skill. The [README](../../README.md), [harnesses adapter](../../docs/harnesses.md), and [guide page 1](../../docs/guide/01-setup.md) have the details. Offer to word their first prompt with them, per [`references/prompting.md`](references/prompting.md).

If cost is the worry, say where the tokens go and how to spend fewer. cosmos spends extra tokens on subagents and review panels. Rerun `/setup-cosmos` and pick a smaller budget or cheaper models. A role set to `auto` or `inherit-parent` runs on the chat's model, which saves tokens when the chat runs on a cheaper model. A shorter panel list runs fewer subagents, one for each entry. Save `/cosmos-mode` for work that needs rigor.

Cosmos adapts upstream `pstack` skills (standard Agent Skills format) for Codex, Claude Code, ZCode, Cindy, Deepseek Harness, and AGY. Each harness maps subagent calls and model identifiers via [`docs/harnesses.md`](../../docs/harnesses.md). Single-vendor harnesses fall back cleanly to their native models/tiers when cross-vendor slugs are unavailable.

## Start a task with `/cosmos-mode`

`/cosmos-mode` matches the task to a playbook, copies the playbook's steps into the task list, and runs the other skills as the steps need them. A good prompt states the goal and how to tell it's done. It doesn't list skills, because a hand-written sequence tends to drop or reorder steps the playbook would keep. Read [`references/prompting.md`](references/prompting.md) before you help word one. [Guide page 2](../../docs/guide/02-cosmos-mode.md) has examples.

Start each non-trivial task with `/cosmos-mode` (or instruct the harness to read `cosmos-mode/SKILL.md`). `/cosmos-mode` spawns `cosmos-agent` (mapped per `docs/harnesses.md`) for delegated steps.

## Pick a skill

The default answer is `/cosmos-mode`, which runs most of the others when its steps need them. Name a skill directly when the user wants more or less of something than the playbook gives. Read the skill before you recommend it, and give one example prompt.

| The user wants to | Skill |
|---|---|
| Do any non-trivial task with rigor | [`/cosmos-mode`](../cosmos-mode/SKILL.md) |
| Grill a 0-to-1 project or very large standalone feature, draft `PRD.md` + `TechStack.md`, cross-verify with an advisor model, and stop before coding | [`/prd`](../prd/SKILL.md) |
| Get a prompt rewritten deeper, not bigger, before sending it: what a top professional would add, their raw material and methods, and an outside check. It returns the prompt and doesn't do the task | [`/sharpen`](../sharpen/SKILL.md) |
| Learn the expert words for what they're building, including words borrowed from neighboring fields, with every cited source checked, and get their description rewritten with them | [`/reframe`](../reframe/SKILL.md) |
| Know how code works now, or where new code should live | [`/how`](../how/SKILL.md) |
| Know why code is shaped this way, or where a number came from | [`/why`](../why/SKILL.md) |
| Understand a change or subsystem, explained plainly | [`/teach`](../teach/SKILL.md) |
| Catch up on their own recent work on a topic | [`/recall`](../recall/SKILL.md) |
| Catch up on what changed in this chat since their last message, in plain words and small visuals, with every item waiting on them listed and decidable from the reply alone | [`/ketchup`](../ketchup/SKILL.md) |
| Know what a small diff could break outside itself | [`/blast-radius`](../blast-radius/SKILL.md) |
| Settle types and module shape before code that crosses a function boundary | [`/architect`](../architect/SKILL.md) |
| Get several attempts at one brief, merged into the best one | [`/arena`](../arena/SKILL.md) |
| Run parallel checks over slices, or race workers, in isolated worktrees | [`/swarm`](../swarm/SKILL.md) |
| Have different models review a diff and try to break it | [`/interrogate`](../interrogate/SKILL.md) |
| Fix a bug test-first when a cheap local test exists | [`/tdd`](../tdd/SKILL.md) |
| Apply TypeScript rules to `.ts` or `.tsx` work | [`/typescript-best-practices`](../typescript-best-practices/SKILL.md) |
| Strip comments before review, using a reviewer that didn't write them | [`/no-comments`](../no-comments/SKILL.md) |
| Clean the branch diff and open a Chinese PR (or safely merge via `/pr merge`) | [`/pr`](../pr/SKILL.md) |
| Clean AI tells out of prose | [`/unslop`](../unslop/SKILL.md) |
| Write docs, an RFC, a README, a PR description, or a commit message to a standard | [`/technical-writing`](../technical-writing/SKILL.md) |
| Hear the last reply again in plain words | [`/bro`](../bro/SKILL.md) |
| Give agents a scripted way to drive the app and prove behavior | [`/create-verification-skill`](../create-verification-skill/SKILL.md) |
| Bring a verification skill and its feature map back in line with the app | [`/maintain-verification-skill`](../maintain-verification-skill/SKILL.md) |
| Formally verify a race, invariant, or other property that tests rarely reach | [`/create-formal-verification-skill`](../create-formal-verification-skill/SKILL.md) |
| Bring a formal verification back in line after the code it covers changed, and learn whether a failure is drift or a bug | [`/maintain-formal-verification-skill`](../maintain-formal-verification-skill/SKILL.md) |
| Show a TLA+ model or a Lean 4 proof as Mermaid charts, with the shortest path to each rule break or unproven gap | [`/statechart`](../statechart/SKILL.md) |
| Vet a performance number before reporting or acting on it | [`/benchmark-checklist`](../benchmark-checklist/SKILL.md) |
| Run a large or cross-cutting change, or one to review after stepping away | [`/figure-it-out`](../figure-it-out/SKILL.md) |
| Keep a decision log during a run, and review it afterward | [`/show-me-your-work`](../show-me-your-work/SKILL.md) |
| Pick a model for each role and a reasoning budget | [`/setup-cosmos`](../setup-cosmos/SKILL.md) |
| Turn their own working habits into a personal mode skill | [`/automate-me`](../automate-me/SKILL.md) |
| Turn what a finished task taught into skill edits | [`/reflect`](../reflect/SKILL.md) |
| Stop agents from repeating the same mistakes in this repo | [`/correct`](../correct/SKILL.md) |
| Audit agent-facing prose, replace enforceable rules with code and checks, and prune the rest by blinded ablation | [`/no-prose`](../no-prose/SKILL.md) |
| Find their way around cosmos | `/cosmos-help` |

If a skill directory next to this one is missing from the table, read its frontmatter and route by its description. Engineering principles live inline in [`cosmos-mode`](../cosmos-mode/SKILL.md) under Principles.

Close calls:

- `/how` explains what the code does. `/why` explains the reasons. `/teach` runs one or both and explains the result plainly.
- `/arena` gives every worker the same brief and merges the best parts. `/swarm` splits work into slices or a race and returns one report.
- `/interrogate` reviews the diff. `/blast-radius` looks for breakage outside the diff and proves the one fact that makes the change safe.
- `/recall` rebuilds context across recent chats. `/ketchup` covers only this chat since the user's last message. Resuming one specific chat or branch is the Session pickup playbook.
- `/figure-it-out` designs one rigorous run. The Autonomous run playbook drives one task to a finish condition.
- `/correct` starts from recurring agent mistakes and encodes fixes. `/no-prose` audits existing docs, rules, and skills top-down and deletes prose that fails blinded ablation.

## Playbooks and principles

Playbooks are step lists inside `/cosmos-mode`, not skills, so they have no slash command. Inside `/cosmos-mode`, describing the task picks one, and these phrases name one directly:

- "babysit this pr" or "check on pr 123" runs Babysit. It drives the PR to merge-ready and stops there. It doesn't merge unless the user asks to merge, land, or ship.
- "open a pr" or `/pr` runs [`playbooks/pr.md`](../cosmos-mode/playbooks/pr.md) steps 1–4 (cleans diff, opens a Chinese PR, then stops). Add `merge` (`/pr merge`, `/pr merge #123`, or `/pr 并合入`) to run step 5 safety gates, squash-merge, verify `MERGED`, and sync the base branch.
- "implement PRD.md" or "prd-drive" runs PRD drive (serial commits on a feature branch via `TASKS.md` + persistent read-only `advisor` and `reviewer`).
- "land the stack" runs Shipping.
- "take over this branch" runs Session pickup.
- "pause safely" runs Pause safely.
- "full autopilot on this queue" runs Autopilot-full. "autopilot, don't merge" runs Autopilot-stack.
- "run the eval playbook" runs Eval.

The Playbooks section of [`cosmos-mode`](../cosmos-mode/SKILL.md) lists every playbook. [Guide page 6](../../docs/guide/06-verify-and-ship.md) covers opening, babysitting, and landing a PR.

For work that spans phases or stacked PRs, asking `/cosmos-mode` for a plan runs the [Multi-phase plan playbook](../cosmos-mode/playbooks/multi-phase-plan.md), which writes the plan and doesn't implement it. For a design question, the Prototype playbook or `/architect` settles it in code first.

Principles are concise inline rules inside [`cosmos-mode`](../cosmos-mode/SKILL.md) that the agent applies and cites in its replies (their 24 standalone leaf directories were pruned after [ablation-eval-1](../../docs/ablation-eval-1.md) showed `+0.00` gain). Steer with their names directly, as in "apply Prove It Works; show me the real output." [Guide page 8](../../docs/guide/08-principles.md) lists all 24.

## Fix a run that went wrong

| Symptom | Fix |
|---|---|
| The mode stopped applying after a few turns | Remind the harness or re-invoke `/cosmos-mode` on the next major turn. |
| A question got treated as the next step of the last task | Say "new task", or say the turn doesn't need the mode. |
| A new model choice had no effect | Run `python3 ~/.cosmos/cosmos-models.py status` to verify `~/.cosmos/models.toml`. |
| Runs cost more than expected | See the cost paragraph under Get set up. |
| A skill appears twice in the slash menu | Ensure only `~/.agents/skills/` (shared), `~/.claude/skills/`, and AGY plugin skills are linked — never `~/.zcode/skills/` or `~/.codex/skills/`. |
| Parallel agents overwrote each other | Give each agent its own git worktree or isolated workspace. |
| An overnight run moved but finished nothing | The autonomous loop needs a check that can pass or fail, not a duration. See [guide page 7](../../docs/guide/07-overnight.md). |
| The reply claims success from a green build | Ask for the real command, flow, stored value, or profile. That's the prove-it-works principle. |

For a run that drifts, [`references/prompting.md`](references/prompting.md) has one-line steers. [Guide page 10](../../docs/guide/10-recipes-and-pitfalls.md) has more pitfalls and the recipes worth copying.

## Make cosmos my own

- [`/automate-me`](../automate-me/SKILL.md) drafts a personal mode skill from the user's own history, to use alongside `/cosmos-mode`.
- [`/reflect`](../reflect/SKILL.md) after a session turns its lessons into skill edits the user approves.
- `/cosmos-mode write a skill for <workflow>` runs the authoring playbook. The eval playbook tests a skill change blind.
- Fix a misbehaving skill in its own commit/PR, not inside the feature work where it went wrong.

[Guide page 9](../../docs/guide/09-make-it-yours.md) covers each of these.

## Reply

Lead with the answer. Give at most one example prompt in a code block, adapted from [`references/recipes.md`](references/recipes.md) when one fits, then the link to that file. Keep it short unless the user asked for the whole map.
