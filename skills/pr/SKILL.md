---
name: pr
description: "Clean the current feature branch diff and open a Chinese Conventional-Commit PR via the cosmos PR playbook, or safely verify and merge directly when invoked with merge (`/pr merge`, `/pr 合入`)."
disable-model-invocation: true
---

# PR

Read and strictly follow [`../cosmos-mode/playbooks/pr.md`](../cosmos-mode/playbooks/pr.md) (map harness tools via [`../../docs/harnesses.md`](../../docs/harnesses.md)):

- Default (`/pr`): execute steps 1–4 to clean the diff, format the Chinese PR title/body, open the PR, and **stop** (never merge unprompted).
- Direct merge (`/pr merge`, `/pr 并合入`, `/pr 合入 [#<pr>]`): also execute step 5 to run pre-merge safety gates (`state=OPEN`, non-draft, no conflicts, CI checks not failing/pending, no `CHANGES_REQUESTED`), run `gh pr merge --squash --delete-branch`, verify `MERGED` + `mergedAt`, and sync the base branch.
