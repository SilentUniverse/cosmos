# cosmos

Reusable agent skills, playbooks, and installers adapted from upstream `pstack` v0.15.51 (`39680ff`).

## Rules

- **Mandatory adaptation log**: Every commit/PR that adds, modifies, renames, or deletes any skill, playbook, agent, installer, resolver script, or resident rule in this repository MUST update [`docs/pstack-adaptations.md`](./docs/pstack-adaptations.md) in the same change to record how it differs from upstream `pstack`.
- **Verification**: Keep `scripts/` and `tests/` Python 3.9+ stdlib-only, and run `python3 scripts/validate-skills.py` and `python3 -m unittest discover -s tests -v` before committing.
