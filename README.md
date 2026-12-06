# cosmos

Multi-harness engineering workflow skills adapted from upstream [`pstack` v0.15.51](https://github.com/cursor/plugins/tree/main/pstack) (by Lauren Tan / [@poteto](https://x.com/poteto)) for daily use across **Codex**, **Claude Code**, **ZCode**, **Cindy**, **Deepseek Harness (DSH)**, and **Antigravity (AGY)**.

## Why cosmos

- **Universal configuration without duplicate loading**: Skills install into the canonical shared root `~/.agents/skills/` (Codex, ZCode, Cindy, DSH), `~/.claude/skills/` (standalone Claude Code), and `~/.gemini/config/plugins/cosmos/skills/` (AGY plugin bundle) — never duplicated into `~/.zcode/skills/` or `~/.codex/skills/`.
- **Low resident context footprint & dynamic Magpie/Cindy model routing**: Global policy (`rules/AGENTS.md`) is <1 KB. Multi-model selection lives in a tiny shortlist `~/.cosmos/models.toml` (`use`, `fast`, `budget`) and is dynamically enriched at runtime by [`scripts/cosmos-models.py`](./scripts/cosmos-models.py) from your local **Magpie** gateway/catalog and **Cindy** multi-engine config — zero hardcoded model names inside skills.
- **Cursor-specific bloat removed**: Drops Cursor marketplace manifests, Slack automations, webhook bot UI helpers, video rendering helpers, binary guide images, and Cursor-only plugin dependencies — see [`docs/pstack-adaptations.md`](./docs/pstack-adaptations.md) for the exact inventory.
- **Empirically pruned skill corpus (33 skills + 2 agents)**: Based on blinded ablation ([`docs/ablation-eval-1.md`](./docs/ablation-eval-1.md)), pruned the 24 standalone `principle-*` leaf directories and consolidated them inline inside `cosmos-mode/SKILL.md`, keeping all 33 high-value workflow skills and tracking candidate enhancements from `CosmosSkills` and `ub-mode` in [`docs/pstack-adaptations.md`](./docs/pstack-adaptations.md).

## Install

### macOS / Linux (Bash)

```bash
./scripts/install.sh
```

Useful flags:
- `--dry-run`: preview every symlink and policy target without modifying `$HOME`
- `--skip-claude-skills`: omit `~/.claude/skills/` when running Claude Code strictly through Cindy (`~/.agents/skills/`)
- `--skills-only`: install skills & AGY plugin without touching existing `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`, `~/.zcode/AGENTS.md`, or `~/.dsh/AGENTS.md`
- `--force`: back up and overwrite non-cosmos policy files or pre-existing directories

### Windows (PowerShell / CMD)

```cmd
install.cmd
```

Or run directly:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install.ps1 -DryRun
powershell -ExecutionPolicy Bypass -File scripts\install.ps1
```

Creates directory junctions (no admin privileges needed) into `%USERPROFILE%\.agents\skills\`, `%USERPROFILE%\.claude\skills\`, and `%USERPROFILE%\.gemini\config\plugins\cosmos\skills\`, plus cleans any owned cosmos links in `.zcode\skills` and `.codex\skills`.

## Get Started

1. Run [`/setup-cosmos`](./skills/setup-cosmos/SKILL.md) (or edit `~/.cosmos/models.toml`) to pick the models you want in `use` and `fast` from your live Magpie / Cindy catalog.
2. Start rigorous engineering tasks with [`/cosmos-mode`](./skills/cosmos-mode/SKILL.md), stating your goal and a checkable done condition.
3. Unsure which skill or playbook fits? Ask [`/cosmos-help`](./skills/cosmos-help/SKILL.md).

See [`docs/harnesses.md`](./docs/harnesses.md) for how tools, subagents, transcripts, and model identifiers translate across Codex, Claude Code, ZCode, Cindy, Deepseek Harness, and AGY, and [`docs/guide/README.md`](./docs/guide/README.md) for the workflow walkthrough.

## Core Entry Points

- [`/cosmos-mode`](./skills/cosmos-mode/SKILL.md) — Orchestrator matching tasks to 22 playbooks (`feature`, `bug-fix`, `refactoring`, `perf-issue`, `hillclimb`, `eval`, `babysit`, `shipping`, `autonomous-run`, `autopilot-full`, `autopilot-stack`, etc.) and spawning [`cosmos-agent`](./agents/cosmos-agent.md) delegates.
- [`/setup-cosmos`](./skills/setup-cosmos/SKILL.md) — Discovers live models from Magpie & Cindy and writes `~/.cosmos/models.toml` (`use`, `fast`, `budget`, optional `[roles]` & `[cindy.engines]`), plus offers `/create-verification-skill` and `/create-formal-verification-skill`.
- [`/cosmos-help`](./skills/cosmos-help/SKILL.md) — Interactive map of skills, playbooks, principles, and troubleshooting.
- All 57 surviving skills live under [`skills/`](./skills/), and validation/install tests run via:

```bash
python3 scripts/validate-skills.py
python3 -m unittest discover -s tests
```

## Documentation & License

- Adaptation changelog & empirical ablation backlog: [`docs/pstack-adaptations.md`](./docs/pstack-adaptations.md)
- Six-harness adapter & anti-duplication topology: [`docs/harnesses.md`](./docs/harnesses.md)
- License: MIT (adapted from upstream `cursor/plugins/pstack`)
