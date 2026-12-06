---
name: setup-cosmos
description: Configure which models cosmos uses from your Magpie, Cindy, and local harness catalogs. Writes ~/.cosmos/models.toml with your chosen model shortlist, fast model, and reasoning budget. Use for /setup-cosmos, "configure cosmos models", "cosmos budget", or changing model choices.
---

# Setup cosmos

Configure `~/.cosmos/models.toml` — a minimal declarative shortlist dynamically enriched at runtime from your local **Magpie** gateway/catalog (`~/.codex/magpie-desktop-models.json`, `~/.config/magpie/settings.json`, `~/.dsh/settings.yaml`) and **Cindy** multi-engine routing (`claude-code`, `codex`, `pi`).

## Steps

### 1. Discover live available models

Run the bundled resolver to inspect the live catalog and current configuration:

```bash
python3 ~/.cosmos/cosmos-models.py discover
python3 ~/.cosmos/cosmos-models.py status
```

Never invent model slugs that do not appear in `discover` (or in the user's explicit input). `inherit-parent` and `auto` are always valid aliases.

### 2. Ask what the user wants to use

Use the active harness's structured question tool (`ask_question` / `AskUserQuestion`, or concise plain text) to confirm three compact choices, showing current values when `~/.cosmos/models.toml` already exists:

1. **Reasoning budget (`budget`) & per-role effort (`[role_efforts]`)**:
   - `highest` (Recommended — automatically selects each model's highest supported level in Magpie/Cindy across all roles by default)
   - Explicit cap (`ultra` / `max` / `xhigh` / `high` / `medium` / `low` — globally caps default effort across roles)
   - Per-role effort overrides under `[role_efforts]` (e.g., `advisor = "medium"`, `swarm_workers = "low"`) when specific roles need lower token spend.
2. **Primary model shortlist (`use`)**:
   - Present the top visible multi-vendor models discovered from Magpie / Cindy (grouped by underlying vendor: OpenAI, Zhipu, Google, Anthropic, DeepSeek, Moonshot, xAI) and let the user pick the 2–5 models they actually want in rotation (order = priority: `#1` drives core code/design roles; top 3 distinct vendors form `arena` / `interrogate` panels; models whose vendor differs from the parent session serve `cross_judge`).
   - Accept either full `<provider>/<model>` IDs or short names (`gpt-6.2-astra`, `GLM-5.4`, `gemini-4-argon`, `deepseek-v4-pro`).
3. **Fast / high-volume worker model (`fast`)** & **Magpie cross-judge bridge (`magpie_judge_bridge`)**:
   - Pick one fast/flash model for `/recall` history mining, `/swarm` routine slices, and `eval` packing (e.g. a `-Flash` or `-mini` model, or `inherit-parent`).
   - Confirm whether single-vendor hosts (standalone Claude Code, AGY) should call the local Magpie gateway (`127.0.0.1:3425`) for read-only `cross_judge` blind reviews (`magpie_judge_bridge = true` by default).
   - Ask whether any specific role (`feature`, `bug-fix`, `advisor`, `reviewer`, `arena_runners`, `interrogate_reviewers`, `cross_judge`, `swarm_workers`) needs a dedicated `[roles]` / `[roles.<role>]` or `[role_efforts]` override; leave both empty by default so everything derives cleanly at highest supported effort from `use` + `fast`.

### 3. Write and verify `~/.cosmos/models.toml`

Write the configuration via `cosmos-models.py set` (or edit `~/.cosmos/models.toml` directly to customize `[roles.<role>]`, `[role_efforts]`, or `[cindy.engines]`):

```bash
python3 ~/.cosmos/cosmos-models.py set \
  --budget "<budget>" \
  --use "<model1>,<model2>,<model3>" \
  --fast "<fast_model>" \
  --magpie-judge-bridge true
```

Add `--role "<role>=<model>"` or `--role-effort "<role>=<level>"` for per-role overrides. Then run `python3 ~/.cosmos/cosmos-models.py status` and show the user the resolved table across `feature`, `bug-fix`, `advisor`, `reviewer`, `arena_runners`, `cross_judge`, `interrogate_reviewers`, `swarm_workers`, and `recall_miners` (including snapped effort levels and Cindy agent mappings). Remind them they can edit `~/.cosmos/models.toml` directly anytime and changes take effect immediately on the next skill run.

### 4. Optional project verification skills

1. Check whether the project already has a `verify-*` skill under `.agents/skills/` or `.claude/skills/`. If not, offer once to generate one with `/create-verification-skill`.
2. Check whether the project has a formal verification skill. If not and the repo involves concurrency, state machines, retries, or parsers, offer once to generate one with `/create-formal-verification-skill`.
