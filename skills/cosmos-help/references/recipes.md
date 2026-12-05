# Prompts worth copying

Swap in the real paths, skills, and done checks. Informal wording works.

## Understand

- `/cosmos-mode read <thread>. restate the underlying issue in your own words.`
- `/sharpen <the prompt you're about to send>`
- `/reframe <what you're building, in your own words>`
- `/cosmos-mode investigate why <symptom>. give me what we know, what data you used, and your best hypotheses. don't change any code yet.`
- `use /how to understand <subsystem>. then use /why to find out why it broke recently.`
- `/recall my work on <topic> from last week, then read <issue>.`
- `/teach me why you implemented it this way and not <other way>. what did you trade off?`
- `/cosmos-mode take over this branch. read the decision log, find what's done, and continue. don't redo finished work.`

## Build

- Bug: `/cosmos-mode <symptom>. repro first, then fix and verify.`
- Bug in an app: `/cosmos-mode repro this with /verify-<app>. if it repros on main, fix it and show me evidence as proof.`
- Bug with a cheap test: `/cosmos-mode repro <bug> first. if there's a cheap test path, /tdd it. then fix and rerun.`
- Feature: `/cosmos-mode add <behavior>. <current output> stays byte-identical. verify both.`
- Refactor: `/cosmos-mode move <code> into one module, zero behavior change. record the current output first and prove it's unchanged after.`
- Perf: `/cosmos-mode <operation> takes <time> on <fixture>. trace it, fix the measured cause, show me before and after.`

## Design and plan

- `/cosmos-mode prototype a few options for <feature>. take screenshots or outputs for me to compare.`
- `/cosmos-mode we need <feature>. /architect it first, and answer open questions with prototypes. let me review before proceeding.`
- `/cosmos-mode write a tutorial for how i would use <new package> first. then /teach me why it beats the current one.`
- `ask /arena for a second opinion on this thread and our approach.`
- `/cosmos-mode turn this design into a plan. small verifiable PRs, each with its own verification steps.`
- `/cosmos-mode plan the migration of <library> to <target>. small verifiable PRs. the result must match the original exactly, bugs included.`

## Review and ship

- `/interrogate the whole branch, but skeptically. don't change anything yet. no nitpicks unless it's a real bug or regression.` Read the Dropped list too.
- `/no-prose <dir or repo>` audits agent-facing markdown, encodes enforceable rules in code and lints, and prunes the rest by blinded ablation.
- `/create-formal-verification-skill prove <property> holds in <module>, even when <steps> interleave or retry.` After merges or refactors in that code: `/maintain-formal-verification-skill`.
- `/swarm check every package under <dir> against its check script. one worker per package. one report.`
- `/cosmos-mode open the pr. small ordered commits, evidence in the description.`
- `/cosmos-mode babysit this pr. get it green.` For status only: `/cosmos-mode check on pr <number>. anything outstanding?`
- `/cosmos-mode land the stack.`

## Away and back

- `/cosmos-mode im going to bed. <goal> in a fresh worktree off <base>. done means <checks>. keep a decision log. don't ask me before committing. keep checking until done. if you're truly stuck after a few hours, stop and write up why.`
- `/show-me-your-work catch me up on what you did last night.` Read its Attention section first.
- `/ketchup` catches you up on this chat since your last message and lists every call that waits on you.
- `/cosmos-mode full autopilot on this queue. each item is independent.`
- `/cosmos-mode autopilot these changes, but don't merge. i'll land them.`
- `/reflect capture what we learned so the next run doesn't repeat it.` Approve only edits that change a future decision.
- `/bro` restates the last reply in plain words.
