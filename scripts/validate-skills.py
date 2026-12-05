#!/usr/bin/env python3
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DISALLOWED_CURSOR_FRONTMATTER = {"icon", "color", "alwaysApply"}
STALE_ACTIVE_TERMS = [
    "poteto-mode",
    "poteto-agent",
    "poteto-help",
    "setup-pstack",
    "make-bot-ui",
    "ketchup-video",
    "bugbot-triage",
    "cursor-team-kit",
    "/deslop",
    "control-ui",
    "control-cli",
    "pstack-models.mdc",
    "SendToUser",
    "~/.cursor/",
    ".cursor-plugin",
    "Task subagent",
    "subagent_type",
    "generalPurpose",
    "run_in_background",
    "AskQuestion",
    "models.md",
    "claude-opus-5",
    "claude-fable-",
    "gemini-4-neon",
    "in-your-own-words",
]
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def parse_frontmatter(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise ValueError(f"{path.relative_to(ROOT)}: missing YAML frontmatter")
    end_idx = text.find("\n---\n", 4)
    if end_idx == -1:
        raise ValueError(f"{path.relative_to(ROOT)}: unterminated YAML frontmatter")
    raw_yaml = text[4:end_idx]
    body = text[end_idx + 5 :]
    meta: dict[str, str] = {}
    lines = raw_yaml.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.strip().startswith("#"):
            i += 1
            continue
        if ":" not in line:
            raise ValueError(f"{path.relative_to(ROOT)}: malformed frontmatter line: {line!r}")
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip()
        if val in {">-", ">", "|", "|-"}:
            block: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                block.append(lines[i].strip())
                i += 1
            meta[key] = " ".join(part for part in block if part)
            continue
        if (val.startswith('"') and val.endswith('"')) or (
            val.startswith("'") and val.endswith("'")
        ):
            val = val[1:-1]
        meta[key] = val
        i += 1
    return meta, body


def check_links(md_path: Path, text: str, errors: list[str]) -> None:
    for match in LINK_RE.finditer(text):
        raw_target = match.group(1).strip()
        if not raw_target or raw_target.startswith(("#", "http://", "https://", "mailto:")):
            continue
        target = raw_target.split("#", 1)[0].split(" ", 1)[0]
        if not target or "<" in target or ">" in target:
            continue
        resolved = (md_path.parent / target).resolve()
        if not resolved.exists():
            errors.append(
                f"{md_path.relative_to(ROOT)}: broken relative link {raw_target!r} -> {resolved}"
            )


def main() -> int:
    errors: list[str] = []
    skill_dirs = sorted(
        p.parent for p in (ROOT / "skills").glob("*/SKILL.md") if p.is_file()
    )
    if not skill_dirs:
        print("error: no skills found under skills/", file=sys.stderr)
        return 1

    seen_names: dict[str, Path] = {}
    frontmatter_bytes = 0
    skill_sizes: list[tuple[int, str]] = []

    for skill_dir in skill_dirs:
        skill_md = skill_dir / "SKILL.md"
        try:
            meta, body = parse_frontmatter(skill_md)
        except ValueError as exc:
            errors.append(str(exc))
            continue

        raw_text = skill_md.read_text(encoding="utf-8")
        end_fm = raw_text.find("\n---\n", 4)
        frontmatter_bytes += len(raw_text[: end_fm + 5].encode("utf-8"))
        skill_sizes.append((skill_md.stat().st_size, str(skill_md.relative_to(ROOT))))

        name = meta.get("name", "")
        desc = meta.get("description", "")
        if not name:
            errors.append(f"{skill_md.relative_to(ROOT)}: empty frontmatter name")
        elif name != skill_dir.name:
            errors.append(
                f"{skill_md.relative_to(ROOT)}: name {name!r} != directory {skill_dir.name!r}"
            )
        if not desc:
            errors.append(f"{skill_md.relative_to(ROOT)}: empty frontmatter description")
        if name in seen_names:
            errors.append(
                f"duplicate skill name {name!r}: {seen_names[name]} and {skill_dir}"
            )
        seen_names[name] = skill_dir

        bad_keys = sorted(DISALLOWED_CURSOR_FRONTMATTER & set(meta.keys()))
        if bad_keys:
            errors.append(
                f"{skill_md.relative_to(ROOT)}: Cursor-only frontmatter keys present: {bad_keys}"
            )

        for md_file in sorted(skill_dir.rglob("*.md")):
            if "scripts/test" in md_file.as_posix():
                continue
            txt = md_file.read_text(encoding="utf-8")
            check_links(md_file, txt, errors)
            for term in STALE_ACTIVE_TERMS:
                if (
                    term == "~/.cursor/"
                    and md_file.name == "SKILL.md"
                    and skill_dir.name == "setup-cosmos"
                ):
                    continue
                if term in txt:
                    errors.append(
                        f"{md_file.relative_to(ROOT)}: stale reference {term!r}"
                    )

    for agent_md in sorted((ROOT / "agents").glob("*.md")):
        try:
            meta, body = parse_frontmatter(agent_md)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if "model" in meta:
            errors.append(
                f"{agent_md.relative_to(ROOT)}: hardcoded model in agent frontmatter breaks cross-harness portability"
            )
        txt = agent_md.read_text(encoding="utf-8")
        check_links(agent_md, txt, errors)
        for term in STALE_ACTIVE_TERMS:
            if term in txt:
                errors.append(f"{agent_md.relative_to(ROOT)}: stale reference {term!r}")

    for doc_md in [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]:
        if not doc_md.exists():
            continue
        txt = doc_md.read_text(encoding="utf-8")
        check_links(doc_md, txt, errors)
        if doc_md.name != "pstack-adaptations.md":
            for term in STALE_ACTIVE_TERMS:
                if (
                    term in {"~/.cursor/", "subagent_type", "AskQuestion"}
                    and doc_md.name == "harnesses.md"
                ):
                    continue
                if term in txt:
                    errors.append(
                        f"{doc_md.relative_to(ROOT)}: stale reference {term!r}"
                    )

    policy_bytes = (ROOT / "rules" / "AGENTS.md").stat().st_size
    top_skills = sorted(skill_sizes, reverse=True)[:5]

    print(f"Validated {len(skill_dirs)} skills and {len(list((ROOT / 'agents').glob('*.md')))} agents")
    print(f"Resident policy bytes (rules/AGENTS.md): {policy_bytes} B (~{policy_bytes // 4} tokens)")
    print(f"Skill catalog frontmatter bytes (all {len(skill_dirs)} skills): {frontmatter_bytes} B (~{frontmatter_bytes // 4} tokens)")
    print("Top 5 largest SKILL.md files:")
    for sz, rel in top_skills:
        print(f"  {sz:5d} B (~{sz // 4:4d} tokens)  {rel}")

    if errors:
        print("\nValidation errors:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("\nAll checks passed cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
