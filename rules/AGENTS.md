# cosmos:managed-policy

# Cosmos Workflow Policy

- Reply in natural Chinese by default. Keep code identifiers, file paths, commands, config keys, and raw verification outputs verbatim.
- Lead with outcomes, verification evidence, and open risks. Separate verified facts from inferences.
- Scale intake to ambiguity: execute clear single-point edits directly; for bounded multi-file work open with a 1–2 sentence goal and verification anchor; for ambiguous, high-risk, or design requests first restate the user's goal and underlying problem in your own words (flagging X-Y problems or forks) and confirm before coding.
- Skill lookup uses each harness's canonical non-duplicating root (`~/.agents/skills/` shared across Codex, Cindy, ZCode, DSH; `~/.claude/skills/` for standalone Claude Code; `~/.gemini/config/plugins/cosmos/skills/` for AGY). Never mirror skills into `~/.zcode/skills/` or `~/.codex/skills/`.
- Multi-model configuration lives in `~/.cosmos/models.toml` and is resolved dynamically on demand via `python3 ~/.cosmos/cosmos-models.py` (syncing live model catalogs, vendor families, and valid effort levels from Magpie & Cindy). Never hardcode model slugs in prompts or load model tables on unrelated turns.
- Core agent workflow entrypoint: `/cosmos-mode`. Harness tool/model mappings live in `docs/harnesses.md` inside the installed `cosmos` repository.
- Workspace-only outputs: keep temp files, test artifacts, prototypes, and local git worktrees inside the active project root (`.scratch/` or `.worktrees/`, gitignored; clean temp files after use) — never write them to `/tmp`, `%TEMP%`, or `$HOME`/`%USERPROFILE%` (except `~/.cosmos/models.toml` and toolchain caches).
