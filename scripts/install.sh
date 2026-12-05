#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOME_DIR="${HOME}"
DRY_RUN=0
FORCE=0
SKIP_CLAUDE_SKILLS=0
SKILLS_ONLY=0
UNINSTALL=0

usage() {
  cat <<'EOF'
Install cosmos workflow skills and agents for Codex, Claude Code, ZCode, Cindy, Deepseek Harness, and AGY.

Usage:
  ./scripts/install.sh [options]

Options:
  --dry-run             Preview changes without modifying the filesystem
  --force               Backup and replace conflicting directories or non-cosmos policy files
  --skip-claude-skills  Do not link ~/.claude/{skills,agents} (when Claude Code runs strictly via Cindy)
  --skills-only         Link skills, agents, and AGY plugin only; leave CLAUDE.md/AGENTS.md untouched
  --uninstall           Remove cosmos-owned links, AGY plugin dir, and cosmos-managed policy files
  --home <path>         Override target HOME directory (useful for testing)
  -h, --help            Show this help message
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --force) FORCE=1 ;;
    --skip-claude-skills) SKIP_CLAUDE_SKILLS=1 ;;
    --skills-only) SKILLS_ONLY=1 ;;
    --uninstall) UNINSTALL=1 ;;
    --home)
      shift
      [ "$#" -gt 0 ] || { echo "error: --home requires a path" >&2; exit 2; }
      HOME_DIR="$1"
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "error: unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
  shift
done

MANAGED_MARKER="# cosmos:managed-policy"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
SHARED_SKILLS_DIR="${HOME_DIR}/.agents/skills"
CLAUDE_SKILLS_DIR="${HOME_DIR}/.claude/skills"
CLAUDE_AGENTS_DIR="${HOME_DIR}/.claude/agents"
ZCODE_SKILLS_DIR="${HOME_DIR}/.zcode/skills"
ZCODE_AGENTS_DIR="${HOME_DIR}/.zcode/agents"
CODEX_SKILLS_DIR="${HOME_DIR}/.codex/skills"
AGY_PLUGIN_DIR="${HOME_DIR}/.gemini/config/plugins/cosmos"
AGY_SKILLS_DIR="${AGY_PLUGIN_DIR}/skills"
AGY_AGENTS_DIR="${AGY_PLUGIN_DIR}/agents"

run_cmd() {
  if [ "$DRY_RUN" -eq 1 ]; then
    printf '[dry-run]'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

realpath_py() {
  python3 - "$1" <<'PY'
import os, sys
print(os.path.realpath(sys.argv[1]))
PY
}

link_points_into_repo() {
  local link_path="$1"
  [ -L "$link_path" ] || return 1
  local target repo_real target_dir
  target="$(readlink "$link_path")"
  if [[ "$target" != /* ]]; then
    target_dir="$(cd "$(dirname "$link_path")" && pwd)"
    target="${target_dir}/${target}"
  fi
  repo_real="$(realpath_py "$ROOT_DIR")"
  target="$(realpath_py "$target")"
  case "$target" in
    "$repo_real"|"$repo_real"/*) return 0 ;;
    *) return 1 ;;
  esac
}

ensure_dir() {
  local d="$1"
  [ -d "$d" ] || run_cmd mkdir -p "$d"
}

ensure_symlink() {
  local src="$1"
  local dst="$2"
  if [ -L "$dst" ]; then
    local cur_real src_real
    cur_real="$(realpath_py "$dst" 2>/dev/null || true)"
    src_real="$(realpath_py "$src")"
    if [ "$cur_real" = "$src_real" ]; then
      return 0
    fi
    if link_points_into_repo "$dst" || [ "$FORCE" -eq 1 ]; then
      run_cmd rm -f "$dst"
    else
      echo "skip: existing symlink not owned by cosmos: $dst -> $(readlink "$dst")"
      return 0
    fi
  elif [ -e "$dst" ]; then
    if [ "$FORCE" -eq 1 ]; then
      local backup="${dst}.cosmos-backup-${TIMESTAMP}"
      echo "backup: $dst -> $backup"
      run_cmd mv "$dst" "$backup"
    else
      echo "skip: existing path not owned by cosmos: $dst (use --force to backup & replace)"
      return 0
    fi
  fi
  run_cmd ln -s "$src" "$dst"
  if [ "$DRY_RUN" -eq 0 ]; then
    echo "link: $dst -> $src"
  fi
}

prune_owned_links() {
  local target_dir="$1"
  local keep_csv="${2:-}"
  [ -d "$target_dir" ] || return 0
  local entry base
  for entry in "$target_dir"/*; do
    [ -e "$entry" ] || [ -L "$entry" ] || continue
    if link_points_into_repo "$entry"; then
      base="$(basename "$entry")"
      if [ -z "$keep_csv" ] || [[ ",${keep_csv}," != *",${base},"* ]]; then
        run_cmd rm -f "$entry"
        if [ "$DRY_RUN" -eq 0 ]; then
          echo "prune: $entry"
        fi
      fi
    fi
  done
}

sync_policy_file() {
  local src="$1"
  local dst="$2"
  ensure_dir "$(dirname "$dst")"
  if [ -f "$dst" ]; then
    if grep -qF "$MANAGED_MARKER" "$dst" 2>/dev/null; then
      if cmp -s "$src" "$dst"; then
        return 0
      fi
      run_cmd cp "$src" "$dst"
      [ "$DRY_RUN" -eq 1 ] || echo "policy: updated $dst"
      return 0
    fi
    if [ "$FORCE" -eq 1 ]; then
      local backup="${dst}.cosmos-backup-${TIMESTAMP}"
      echo "backup: $dst -> $backup"
      run_cmd cp "$dst" "$backup"
      run_cmd cp "$src" "$dst"
      [ "$DRY_RUN" -eq 1 ] || echo "policy: replaced $dst"
    else
      echo "skip: existing user policy preserved: $dst (use --force to backup & replace)"
    fi
    return 0
  fi
  run_cmd cp "$src" "$dst"
  [ "$DRY_RUN" -eq 1 ] || echo "policy: installed $dst"
}

write_agy_manifest() {
  local manifest="${AGY_PLUGIN_DIR}/plugin.json"
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[dry-run] write $manifest"
    return 0
  fi
  cat > "$manifest" <<'EOF'
{
  "name": "cosmos",
  "displayName": "Cosmos",
  "description": "Multi-harness engineering workflow skills adapted from pstack for Codex, Claude Code, ZCode, Cindy, Deepseek Harness, and AGY.",
  "version": "0.1.0",
  "repository": "https://github.com/SilentUniverse/cosmos",
  "suggestedPrompts": [
    "/cosmos-mode 复现并根因修复一个问题，附带验证证据",
    "/interrogate 对当前分支改动执行实跑对抗审查",
    "/setup-cosmos 配置各角色的模型与推理预算"
  ]
}
EOF
  echo "manifest: $manifest"
}

do_uninstall() {
  prune_owned_links "$SHARED_SKILLS_DIR" ""
  prune_owned_links "$CLAUDE_SKILLS_DIR" ""
  prune_owned_links "$CLAUDE_AGENTS_DIR" ""
  prune_owned_links "$ZCODE_SKILLS_DIR" ""
  prune_owned_links "$ZCODE_AGENTS_DIR" ""
  prune_owned_links "$CODEX_SKILLS_DIR" ""
  prune_owned_links "$AGY_SKILLS_DIR" ""
  prune_owned_links "$AGY_AGENTS_DIR" ""

  if [ -L "${HOME_DIR}/.cosmos/cosmos-models.py" ] && link_points_into_repo "${HOME_DIR}/.cosmos/cosmos-models.py"; then
    run_cmd rm -f "${HOME_DIR}/.cosmos/cosmos-models.py"
    [ "$DRY_RUN" -eq 1 ] || echo "remove: ${HOME_DIR}/.cosmos/cosmos-models.py"
  fi

  if [ -d "$AGY_PLUGIN_DIR" ]; then
    run_cmd rm -rf "$AGY_PLUGIN_DIR"
    [ "$DRY_RUN" -eq 1 ] || echo "remove: $AGY_PLUGIN_DIR"
  fi

  local policy_file
  for policy_file in \
    "${HOME_DIR}/.claude/CLAUDE.md" \
    "${HOME_DIR}/.codex/AGENTS.md" \
    "${HOME_DIR}/.zcode/AGENTS.md" \
    "${HOME_DIR}/.dsh/AGENTS.md"; do
    if [ -f "$policy_file" ] && grep -qF "$MANAGED_MARKER" "$policy_file" 2>/dev/null; then
      run_cmd rm -f "$policy_file"
      [ "$DRY_RUN" -eq 1 ] || echo "remove: $policy_file"
    fi
  done
}

if [ "$UNINSTALL" -eq 1 ]; then
  do_uninstall
  exit 0
fi

SKILL_DIRS=()
SKILL_NAMES=()
for skill_md in "${ROOT_DIR}/skills/"*/SKILL.md; do
  [ -f "$skill_md" ] || continue
  skill_dir="$(dirname "$skill_md")"
  skill_name="$(basename "$skill_dir")"
  SKILL_DIRS+=("$skill_dir")
  SKILL_NAMES+=("$skill_name")
done

AGENT_FILES=()
AGENT_NAMES=()
for agent_md in "${ROOT_DIR}/agents/"*.md; do
  [ -f "$agent_md" ] || continue
  AGENT_FILES+=("$agent_md")
  AGENT_NAMES+=("$(basename "$agent_md")")
done

KEEP_SKILLS_CSV="$(IFS=,; echo "${SKILL_NAMES[*]}")"
KEEP_AGENTS_CSV="$(IFS=,; echo "${AGENT_NAMES[*]}")"

ensure_dir "$SHARED_SKILLS_DIR"
ensure_dir "$ZCODE_AGENTS_DIR"
ensure_dir "$AGY_SKILLS_DIR"
ensure_dir "$AGY_AGENTS_DIR"
ensure_dir "${AGY_PLUGIN_DIR}/rules"
if [ "$SKIP_CLAUDE_SKILLS" -eq 0 ]; then
  ensure_dir "$CLAUDE_SKILLS_DIR"
  ensure_dir "$CLAUDE_AGENTS_DIR"
fi

# Prevent duplicate skill loading in ZCode and Codex (they already read ~/.agents/skills)
prune_owned_links "$ZCODE_SKILLS_DIR" ""
prune_owned_links "$CODEX_SKILLS_DIR" ""

prune_owned_links "$SHARED_SKILLS_DIR" "$KEEP_SKILLS_CSV"
prune_owned_links "$AGY_SKILLS_DIR" "$KEEP_SKILLS_CSV"
prune_owned_links "$ZCODE_AGENTS_DIR" "$KEEP_AGENTS_CSV"
prune_owned_links "$AGY_AGENTS_DIR" "$KEEP_AGENTS_CSV"
if [ "$SKIP_CLAUDE_SKILLS" -eq 0 ]; then
  prune_owned_links "$CLAUDE_SKILLS_DIR" "$KEEP_SKILLS_CSV"
  prune_owned_links "$CLAUDE_AGENTS_DIR" "$KEEP_AGENTS_CSV"
fi

for i in "${!SKILL_DIRS[@]}"; do
  src="${SKILL_DIRS[$i]}"
  name="${SKILL_NAMES[$i]}"
  ensure_symlink "$src" "${SHARED_SKILLS_DIR}/${name}"
  ensure_symlink "$src" "${AGY_SKILLS_DIR}/${name}"
  if [ "$SKIP_CLAUDE_SKILLS" -eq 0 ]; then
    ensure_symlink "$src" "${CLAUDE_SKILLS_DIR}/${name}"
  fi
done

for i in "${!AGENT_FILES[@]}"; do
  src="${AGENT_FILES[$i]}"
  name="${AGENT_NAMES[$i]}"
  ensure_symlink "$src" "${ZCODE_AGENTS_DIR}/${name}"
  ensure_symlink "$src" "${AGY_AGENTS_DIR}/${name}"
  if [ "$SKIP_CLAUDE_SKILLS" -eq 0 ]; then
    ensure_symlink "$src" "${CLAUDE_AGENTS_DIR}/${name}"
  fi
done

ensure_dir "${HOME_DIR}/.cosmos"
ensure_symlink "${ROOT_DIR}/scripts/cosmos-models.py" "${HOME_DIR}/.cosmos/cosmos-models.py"

write_agy_manifest
sync_policy_file "${ROOT_DIR}/rules/AGENTS.md" "${AGY_PLUGIN_DIR}/rules/AGENTS.md"

if [ "$SKILLS_ONLY" -eq 0 ]; then
  for policy_dst in \
    "${HOME_DIR}/.claude/CLAUDE.md" \
    "${HOME_DIR}/.codex/AGENTS.md" \
    "${HOME_DIR}/.zcode/AGENTS.md" \
    "${HOME_DIR}/.dsh/AGENTS.md"; do
    sync_policy_file "${ROOT_DIR}/rules/AGENTS.md" "$policy_dst"
  done
fi

echo ""
echo "Installed ${#SKILL_NAMES[@]} skills and ${#AGENT_NAMES[@]} agents from ${ROOT_DIR}"
echo "  Shared skills (Codex/ZCode/Cindy/DSH): ${SHARED_SKILLS_DIR}"
echo "  ZCode agents:                          ${ZCODE_AGENTS_DIR}"
if [ "$SKIP_CLAUDE_SKILLS" -eq 0 ]; then
  echo "  Claude Code skills & agents:           ${CLAUDE_SKILLS_DIR}, ${CLAUDE_AGENTS_DIR}"
else
  echo "  Claude Code skills & agents:           skipped (--skip-claude-skills)"
fi
echo "  AGY plugin bundle:                     ${AGY_PLUGIN_DIR}"
echo "  Model resolver CLI:                    ${HOME_DIR}/.cosmos/cosmos-models.py"
if [ -f "${HOME_DIR}/.cosmos/models.toml" ]; then
  echo "  Multi-model config:                    ${HOME_DIR}/.cosmos/models.toml (kept)"
else
  echo "  Multi-model config:                    not yet created (run /setup-cosmos or python3 ~/.cosmos/cosmos-models.py set)"
fi
