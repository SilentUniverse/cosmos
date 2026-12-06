#!/usr/bin/env python3
"""Dynamic multi-model resolver & Magpie/Cindy catalog bridge for Cosmos skills.

Compatible with Python 3.9+ standard library only (zero third-party dependencies).
Reads user shortlist from ~/.cosmos/models.toml and enriches it dynamically from:
  - Magpie live local gateway (/v1/models) & ~/.codex/magpie-desktop-models.json
  - Magpie client hiddenModels (~/.config/magpie/settings.json)
  - Deepseek Harness Magpie provider wire-protocol blocks (~/.dsh/settings.yaml)
  - Cindy engine routing ([cindy.engines] -> claude-code | codex | pi)
  - Standalone Claude Code env tier mappings (~/.claude/settings.json)
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

EFFORT_LADDER = ["low", "medium", "high", "xhigh", "max", "ultra"]
BUDGET_ALIASES = {
    "highest": "highest",
    "small": "medium",
    "medium": "high",
    "large": "xhigh",
    "low": "low",
    "high": "high",
    "xhigh": "xhigh",
    "max": "max",
    "ultra": "ultra",
}

DEEP_ROLES = {
    "feature",
    "refactoring",
    "feature, refactoring",
    "bug-fix",
    "perf-issue",
    "hillclimb",
    "judgment",
    "judgment and prose",
}
FAST_ROLES = {"swarm_workers", "swarm workers", "recall_miners", "eval_dispatcher", "fast"}
PANEL_ROLES = {"arena_runners", "arena runners", "interrogate_reviewers", "interrogate reviewers"}
ADVISOR_ROLES = {"advisor"}
REVIEWER_ROLES = {"reviewer"}
JUDGE_ROLES = {"cross_judge", "arena cross-judge pool", "trail_reviewer", "ablation_judge", "advisor", "reviewer"}
VALID_CINDY_AGENTS = {"claude-code", "codex", "pi", "acp"}

DEFAULT_CINDY_ENGINES = {
    "codex/*": "codex",
    "gpt-*": "codex",
    "zcode/*": "claude-code",
    "zai/*": "claude-code",
    "claude-*": "claude-code",
    "kiro/*": "claude-code",
    "opencode-go/*": "pi",
    "auto/*": "pi",
    "cursor/*": "pi",
}


def strip_toml_comments(line: str) -> str:
    in_str: str | None = None
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_str == '"':
            escaped = True
            continue
        if ch in ('"', "'"):
            if in_str is None:
                in_str = ch
            elif in_str == ch:
                in_str = None
            continue
        if ch == "#" and in_str is None:
            return line[:idx]
    return line


def parse_toml_value(raw: str) -> Any:
    s = raw.strip()
    if s in ("true", "false"):
        return s == "true"
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        return s[1:-1]
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        items: list[Any] = []
        cur: list[str] = []
        in_str: str | None = None
        escaped = False
        for ch in inner:
            if escaped:
                cur.append(ch)
                escaped = False
                continue
            if ch == "\\" and in_str == '"':
                cur.append(ch)
                escaped = True
                continue
            if ch in ('"', "'"):
                if in_str is None:
                    in_str = ch
                elif in_str == ch:
                    in_str = None
                cur.append(ch)
                continue
            if ch == "," and in_str is None:
                part = "".join(cur).strip()
                if part:
                    items.append(parse_toml_value(part))
                cur = []
                continue
            cur.append(ch)
        tail = "".join(cur).strip()
        if tail:
            items.append(parse_toml_value(tail))
        return items
    try:
        return int(s)
    except ValueError:
        return s


def parse_simple_toml(text: str) -> dict[str, Any]:
    root: dict[str, Any] = {}
    cur_section: dict[str, Any] = root
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        clean = strip_toml_comments(lines[i]).strip()
        i += 1
        if not clean:
            continue
        if clean.startswith("[") and clean.endswith("]"):
            sec_path = clean[1:-1].strip()
            parts = [p.strip().strip('"').strip("'") for p in sec_path.split(".")]
            target = root
            for part in parts:
                target = target.setdefault(part, {})
            cur_section = target
            continue
        if "=" not in clean:
            continue
        key_raw, val_raw = clean.split("=", 1)
        key = key_raw.strip().strip('"').strip("'")
        val_acc = val_raw.strip()
        while val_acc.startswith("[") and not val_acc.endswith("]") and i < len(lines):
            nxt = strip_toml_comments(lines[i]).strip()
            i += 1
            if nxt:
                val_acc += " " + nxt
        cur_section[key] = parse_toml_value(val_acc)
    return root


def infer_vendor(slug: str) -> str:
    if not slug or slug in ("inherit-parent", "auto", "auto/auto", "cursor/auto"):
        return "inherit"
    core = slug.lower()
    if "/" in core:
        core = core.split("/")[-1]
    core = core.split("@", 1)[0].split("[", 1)[0].split(":", 1)[0]
    if core.startswith(("gpt-", "o1", "o3", "o4", "codex")):
        return "openai"
    if core.startswith(("claude-", "opus", "sonnet", "haiku", "fable", "mythos")):
        return "anthropic"
    if core.startswith("gemini-"):
        return "google"
    if core.startswith("glm-"):
        return "zhipu"
    if core.startswith("deepseek-"):
        return "deepseek"
    if core.startswith(("kimi-", "moonshot-")):
        return "moonshot"
    if core.startswith("grok-"):
        return "xai"
    if core.startswith("qwen"):
        return "alibaba"
    if core.startswith(("hy", "hunyuan")):
        return "tencent"
    return core.split("-", 1)[0]


def read_magpie_gateway_auth(home: Path) -> tuple[str, dict[str, str]]:
    base_url = "http://127.0.0.1:3425"
    gw_file = home / ".config" / "magpie" / "gateway.json"
    if gw_file.is_file():
        try:
            gw = json.loads(gw_file.read_text(encoding="utf-8"))
            if gw.get("addr"):
                base_url = f"http://{gw['addr']}"
        except Exception:
            pass

    token = "magpie"
    extra_headers: dict[str, str] = {"x-openai-actor-authorization": "magpie"}
    codex_toml = home / ".codex" / "config.toml"
    if codex_toml.is_file():
        try:
            txt = codex_toml.read_text(encoding="utf-8", errors="ignore")
            m_blk = re.search(r"\[model_providers\.magpie\](.*?)(?:\n\[|\Z)", txt, re.S)
            if m_blk:
                blk = m_blk.group(1)
                m_tok = re.search(r'experimental_bearer_token\s*=\s*"([^"]+)"', blk)
                if m_tok:
                    token = m_tok.group(1)
                m_url = re.search(r'base_url\s*=\s*"([^"]+)"', blk)
                if m_url:
                    base_url = re.sub(r"/v1/?$", "", m_url.group(1).rstrip("/"))
        except Exception:
            pass
    headers = {"Authorization": f"Bearer {token}", **extra_headers}
    return base_url, headers


def discover_catalog(
    home: Path,
    cindy_map: dict[str, str] | None = None,
    cindy_providers: dict[str, str] | None = None,
    cindy_efforts: dict[str, list[str]] | None = None,
) -> dict[str, dict[str, Any]]:
    cindy_rules = cindy_map or DEFAULT_CINDY_ENGINES
    provider_rules = cindy_providers or {}
    effort_rules = cindy_efforts or {}
    catalog: dict[str, dict[str, Any]] = {}

    hidden_all: set[str] = set()
    mp_settings = home / ".config" / "magpie" / "settings.json"
    if mp_settings.is_file():
        try:
            st = json.loads(mp_settings.read_text(encoding="utf-8"))
            hm = st.get("hiddenModels", {})
            if isinstance(hm, dict):
                sets = [set(v) for v in hm.values() if isinstance(v, list)]
                if sets:
                    hidden_all = set.intersection(*sets)
        except Exception:
            pass

    def upsert(slug: str, **kwargs: Any) -> None:
        if not slug:
            return
        entry = catalog.setdefault(
            slug,
            {
                "slug": slug,
                "vendor": infer_vendor(slug),
                "provider": slug.split("/", 1)[0] if "/" in slug else "default",
                "efforts": [],
                "default_effort": None,
                "wire_api": "openai-completions",
                "cindy_engine": resolve_cindy_engine(slug, cindy_rules),
                "hidden": slug in hidden_all,
                "sources": [],
            },
        )
        for k, v in kwargs.items():
            if k == "source":
                if v not in entry["sources"]:
                    entry["sources"].append(v)
            elif v is not None and (not entry.get(k) or k in ("wire_api", "efforts", "default_effort", "provider")):
                entry[k] = v

    # 1. Magpie desktop models JSON (rich effort metadata)
    mp_models_file = home / ".codex" / "magpie-desktop-models.json"
    if mp_models_file.is_file():
        try:
            items = json.loads(mp_models_file.read_text(encoding="utf-8")).get("models", [])
            for m in items:
                slug = m.get("slug")
                effs = [
                    x.get("effort") if isinstance(x, dict) else str(x)
                    for x in (m.get("supported_reasoning_levels") or [])
                    if x
                ]
                wire = "openai-responses" if (slug or "").startswith(("codex/", "gpt-")) else "openai-completions"
                upsert(
                    slug,
                    efforts=effs,
                    default_effort=m.get("default_reasoning_level"),
                    wire_api=wire,
                    context_window=m.get("context_window"),
                    source="magpie-catalog",
                )
        except Exception:
            pass

    # 2. DSH settings.yaml Magpie provider wire-protocol mapping
    dsh_yaml = home / ".dsh" / "settings.yaml"
    if dsh_yaml.is_file():
        try:
            cur_wire = "openai-completions"
            for line in dsh_yaml.read_text(encoding="utf-8", errors="ignore").splitlines():
                m_sec = re.match(r"^\s{2,4}(magpie(?:-responses|-anthropic)?):\s*$", line)
                if m_sec:
                    sec = m_sec.group(1)
                    cur_wire = (
                        "openai-responses"
                        if sec == "magpie-responses"
                        else "anthropic-messages"
                        if sec == "magpie-anthropic"
                        else "openai-completions"
                    )
                    continue
                m_id = re.match(r"^\s*-\s*id:\s*(\S+)", line)
                if m_id:
                    upsert(m_id.group(1).strip(), wire_api=cur_wire, source="dsh-magpie")
        except Exception:
            pass

    # 3. Live Magpie gateway /v1/models (fast local probe)
    base_url, headers = read_magpie_gateway_auth(home)
    try:
        req = urllib.request.Request(f"{base_url}/v1/models", headers=headers)
        with urllib.request.urlopen(req, timeout=1.2) as resp:
            data = json.loads(resp.read().decode("utf-8")).get("data", [])
            for item in data:
                mid = item.get("id")
                if mid:
                    upsert(mid, provider=item.get("owned_by") or None, source="magpie-live")
    except Exception:
        pass

    # 4. Concrete Cindy plugin/ACP models & explicit effort overrides from [cindy.efforts] / [cindy.providers]
    for slug, effs in effort_rules.items():
        if any(ch in slug for ch in "*?["):
            continue
        if slug in catalog:
            catalog[slug]["efforts"] = list(effs)
            continue
        prov = resolve_cindy_provider(slug, provider_rules)
        upsert(
            slug,
            provider=prov or "cindy-plugin",
            efforts=list(effs),
            wire_api="cindy-acp" if resolve_cindy_engine(slug, cindy_rules) == "acp" else "cindy-native",
            source="cindy-config",
        )
    for slug, prov in provider_rules.items():
        if any(ch in slug for ch in "*?["):
            continue
        if slug in catalog:
            catalog[slug]["provider"] = prov
            continue
        upsert(
            slug,
            provider=prov,
            efforts=resolve_cindy_efforts(slug, effort_rules) or None,
            wire_api="cindy-acp" if resolve_cindy_engine(slug, cindy_rules) == "acp" else "cindy-native",
            source="cindy-config",
        )

    return catalog


def resolve_cindy_engine(slug: str, cindy_rules: dict[str, str]) -> str:
    for pat, eng in cindy_rules.items():
        if fnmatch.fnmatchcase(slug, pat) or fnmatch.fnmatchcase(slug.lower(), pat.lower()):
            return eng
    v = infer_vendor(slug)
    if v == "openai":
        return "codex"
    if v in ("anthropic", "zhipu"):
        return "claude-code"
    return "pi"


def resolve_cindy_provider(slug: str, cindy_providers: dict[str, str]) -> str | None:
    for pat, prov in cindy_providers.items():
        if fnmatch.fnmatchcase(slug, pat) or fnmatch.fnmatchcase(slug.lower(), pat.lower()):
            return prov
    return None


def resolve_cindy_efforts(slug: str, cindy_efforts: dict[str, list[str]]) -> list[str]:
    for pat, effs in cindy_efforts.items():
        if fnmatch.fnmatchcase(slug, pat) or fnmatch.fnmatchcase(slug.lower(), pat.lower()):
            return list(effs)
    return []


def normalize_cindy_agent(
    raw_agent: str | None,
    slug: str,
    cindy_rules: dict[str, str],
    meta: dict[str, Any] | None = None,
) -> str:
    if raw_agent:
        cand = raw_agent.strip().lower()
        if cand == "claude":
            cand = "claude-code"
        if cand in VALID_CINDY_AGENTS:
            return cand
    inferred = (meta or {}).get("cindy_engine") or resolve_cindy_engine(slug, cindy_rules)
    return inferred if inferred in VALID_CINDY_AGENTS else "pi"


def match_catalog_slug(query: str, catalog: dict[str, dict[str, Any]]) -> str:
    q = query.strip()
    if q in ("inherit-parent", "auto") or q in catalog:
        return q
    ql = q.lower()
    # Case-insensitive exact match
    for k in catalog:
        if k.lower() == ql:
            return k
    # Suffix match after provider/ (prefer non-auto/ provider first)
    non_auto = [k for k in catalog if not k.startswith("auto/") and k.split("/", 1)[-1].lower() == ql]
    if non_auto:
        return non_auto[0]
    any_suf = [k for k in catalog if k.split("/", 1)[-1].lower() == ql]
    if any_suf:
        return any_suf[0]
    # Substring fallback (prefer non-auto)
    sub = [k for k in catalog if not k.startswith("auto/") and ql in k.lower()]
    if sub:
        return sub[0]
    return q


def detect_active_harness(explicit_harness: str) -> str:
    if explicit_harness and explicit_harness != "auto":
        return explicit_harness
    env = os.environ
    if env.get("ORCA_PANE_KEY") or env.get("ORCA_AGENT_HOOK_PORT") or env.get("CINDY_TASK_ID"):
        return "cindy"
    if env.get("ANTIGRAVITY_LS_ADDRESS") or env.get("ANTIGRAVITY_CSRF_TOKEN"):
        return "agy"
    if env.get("ZCODE_SESSION_ID") or env.get("ZCODE_HOME"):
        return "zcode"
    if env.get("DSH_HOME") or env.get("DSH_SESSION_ID"):
        return "dsh"
    if env.get("CODEX_SANDBOX") or env.get("CODEX_THREAD_ID") or env.get("CODEX_CI"):
        return "codex"
    if env.get("CLAUDECODE") or env.get("CLAUDE_CODE_ENTRYPOINT"):
        return "claude"
    return "generic"


def snap_effort(budget: str, delta: int, supported: list[str], prefer_lower: bool = False) -> str | None:
    base = BUDGET_ALIASES.get(budget.lower(), "highest")
    if base == "highest":
        if not supported:
            max_idx = EFFORT_LADDER.index("max")
            return EFFORT_LADDER[max(0, min(len(EFFORT_LADDER) - 1, max_idx + delta))]
        valid_indices = sorted(EFFORT_LADDER.index(e) for e in supported if e in EFFORT_LADDER)
        if not valid_indices:
            return supported[-1]
        pos = max(0, min(len(valid_indices) - 1, len(valid_indices) - 1 + delta))
        return EFFORT_LADDER[valid_indices[pos]]

    idx = EFFORT_LADDER.index(base) if base in EFFORT_LADDER else len(EFFORT_LADDER) - 1
    target_idx = max(0, min(len(EFFORT_LADDER) - 1, idx + delta))
    if not supported:
        return EFFORT_LADDER[target_idx]
    valid_indices = [EFFORT_LADDER.index(e) for e in supported if e in EFFORT_LADDER]
    if not valid_indices:
        return supported[-1]
    # Nearest supported effort level; break ties lower if requested, higher otherwise
    chosen = min(
        valid_indices,
        key=lambda i: (abs(i - target_idx), i if prefer_lower else -i),
    )
    return EFFORT_LADDER[chosen]


def detect_parent_model(home: Path, harness: str, explicit_parent: str | None) -> str:
    if explicit_parent:
        return explicit_parent
    if harness == "claude":
        cs = home / ".claude" / "settings.json"
        if cs.is_file():
            try:
                env = json.loads(cs.read_text(encoding="utf-8")).get("env", {})
                if env.get("ANTHROPIC_MODEL"):
                    return str(env["ANTHROPIC_MODEL"])
            except Exception:
                pass
        return "claude-opus"
    if harness == "codex":
        ct = home / ".codex" / "config.toml"
        if ct.is_file():
            m = re.search(r'^\s*model\s*=\s*"([^"]+)"', ct.read_text(encoding="utf-8", errors="ignore"), re.M)
            if m:
                return m.group(1)
        return "gpt-6"
    if harness == "agy":
        return "gemini-4"
    return "unknown"


def lookup_role_entry(mapping: dict[str, Any], role: str) -> Any:
    if not mapping:
        return None
    norm = role.strip().lower()
    for key in (role, norm, norm.replace(" ", "_"), norm.replace("-", "_"), norm.replace("_", "-")):
        if key in mapping:
            return mapping[key]
    return None


def get_role_spec(role: str, cfg: dict[str, Any]) -> dict[str, Any]:
    raw = lookup_role_entry(cfg.get("roles", {}), role)
    return dict(raw) if isinstance(raw, dict) else {}


def resolve_role_effort_target(role: str, cfg: dict[str, Any]) -> str:
    eff = lookup_role_entry(cfg.get("role_efforts", {}), role)
    if isinstance(eff, str) and eff.strip():
        return eff.strip()
    spec = get_role_spec(role, cfg)
    if isinstance(spec.get("effort"), str) and spec["effort"].strip():
        return spec["effort"].strip()
    return str(cfg.get("budget", "highest"))


def load_user_config(home: Path) -> dict[str, Any]:
    toml_path = home / ".cosmos" / "models.toml"
    if toml_path.is_file():
        cfg = parse_simple_toml(toml_path.read_text(encoding="utf-8"))
    else:
        cfg = {}
    cindy_sec = cfg.get("cindy", {}) or {}
    user_engines = dict(cindy_sec.get("engines", {}) or {})
    merged_engines = dict(user_engines)
    for k, v in DEFAULT_CINDY_ENGINES.items():
        merged_engines.setdefault(k, v)
    cindy_providers = {
        str(k): str(v).strip()
        for k, v in (cindy_sec.get("providers", {}) or {}).items()
        if str(v).strip()
    }
    raw_efforts = cindy_sec.get("efforts", {}) or {}
    cindy_efforts: dict[str, list[str]] = {}
    for k, v in raw_efforts.items():
        if isinstance(v, list):
            vals = [str(x).strip() for x in v if str(x).strip()]
        elif isinstance(v, str) and v.strip():
            vals = [x.strip() for x in v.split(",") if x.strip()]
        else:
            vals = []
        if vals:
            cindy_efforts[str(k)] = vals
    return {
        "budget": str(cfg.get("budget", "highest")),
        "use": [str(x) for x in cfg.get("use", []) if str(x).strip()],
        "fast": str(cfg.get("fast", "")).strip(),
        "magpie_judge_bridge": bool(cfg.get("magpie_judge_bridge", True)),
        "roles": dict(cfg.get("roles", {}) or {}),
        "role_efforts": {str(k): str(v) for k, v in (cfg.get("role_efforts", {}) or {}).items() if str(v).strip()},
        "cindy_engines": merged_engines,
        "cindy_providers": cindy_providers,
        "cindy_efforts": cindy_efforts,
        "config_path": str(toml_path),
        "exists": toml_path.is_file(),
    }


def derive_role_models(
    role: str,
    cfg: dict[str, Any],
    catalog: dict[str, dict[str, Any]],
    parent_vendor: str,
) -> tuple[list[str], int]:
    norm = role.strip().lower()
    override = lookup_role_entry(cfg["roles"], role)
    use = [match_catalog_slug(x, catalog) for x in cfg["use"]]
    fast = match_catalog_slug(cfg["fast"], catalog) if cfg["fast"] else (use[-1] if use else "inherit-parent")

    if isinstance(override, dict) and override.get("model") is not None:
        om = override["model"]
        raw_list = om if isinstance(om, list) else [x.strip() for x in str(om).split(",") if x.strip()]
        resolved = [match_catalog_slug(str(x), catalog) for x in raw_list]
    elif override is not None and not isinstance(override, dict):
        raw_list = override if isinstance(override, list) else [x.strip() for x in str(override).split(",") if x.strip()]
        resolved = [match_catalog_slug(str(x), catalog) for x in raw_list]
    elif norm in DEEP_ROLES:
        resolved = [use[0] if use else "inherit-parent"]
    elif norm in FAST_ROLES:
        resolved = [fast]
    elif norm in PANEL_ROLES:
        if not use:
            resolved = ["inherit-parent", "inherit-parent"]
        else:
            picked: list[str] = []
            seen_vendors: set[str] = set()
            for m in use:
                v = infer_vendor(m)
                if v not in seen_vendors and len(picked) < 3:
                    picked.append(m)
                    seen_vendors.add(v)
            for m in use:
                if m not in picked and len(picked) < 3:
                    picked.append(m)
            if len(picked) == 1:
                picked.append(picked[0])
            resolved = picked
    elif norm in ADVISOR_ROLES:
        rev_spec = lookup_role_entry(cfg["roles"], "reviewer")
        if isinstance(rev_spec, dict) and rev_spec.get("model"):
            rev_model = match_catalog_slug(str(rev_spec["model"]), catalog)
            rev_vendor = infer_vendor(rev_model)
        elif isinstance(rev_spec, str) and rev_spec.strip():
            rev_vendor = infer_vendor(match_catalog_slug(rev_spec.strip(), catalog))
        else:
            rev_cands = [m for m in use if infer_vendor(m) not in ("inherit", parent_vendor)]
            rev_vendor = infer_vendor(rev_cands[0]) if rev_cands else ""
        distinct = [m for m in use if infer_vendor(m) not in ("inherit", parent_vendor, rev_vendor)]
        fallback = [m for m in use if infer_vendor(m) not in ("inherit", parent_vendor)]
        if distinct:
            resolved = [distinct[0]]
        elif fallback:
            resolved = [fallback[0]]
        else:
            resolved = [use[0] if use else "inherit-parent"]
    elif norm in JUDGE_ROLES:
        candidates = [
            m
            for m in use
            if infer_vendor(m) not in ("inherit", parent_vendor)
        ]
        resolved = candidates[:1] if (norm in REVIEWER_ROLES and candidates) else (candidates if candidates else ([use[0]] if use else ["inherit-parent"]))
    else:
        resolved = [use[0] if use else "inherit-parent"]

    return resolved, 0


def format_harness_target(
    slug: str,
    effort: str | None,
    harness: str,
    role: str,
    cfg: dict[str, Any],
    catalog: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    meta = catalog.get(slug, {})
    vendor = infer_vendor(slug)
    cindy_engine = meta.get("cindy_engine") or resolve_cindy_engine(slug, cfg["cindy_engines"])
    is_judge = role.strip().lower() in JUDGE_ROLES

    if slug in ("inherit-parent", "auto"):
        return {
            "slug": "inherit-parent",
            "vendor": "inherit",
            "effort": effort,
            "dispatch": "native-inherit",
            "harness_params": {"omit_model": True},
        }

    if harness == "codex":
        # Codex supports Magpie / Codex model slugs directly when present in magpie-desktop-models.json
        codex_slug = slug[len("codex/") :] if slug.startswith("codex/") and slug[len("codex/") :] in catalog else slug
        return {
            "slug": slug,
            "vendor": vendor,
            "effort": effort,
            "dispatch": "native-subagent",
            "harness_params": {"tool": "spawn_agent", "model": codex_slug, "reasoning_effort": effort},
        }

    if harness == "cindy":
        role_spec = get_role_spec(role, cfg)
        agent = normalize_cindy_agent(role_spec.get("agent"), slug, cfg["cindy_engines"], meta)
        label = re.sub(r"[^a-zA-Z0-9_-]+", "_", role.strip().lower()).strip("_")[:32] or "worker"
        fast_val: bool | str = role_spec["fast"] if "fast" in role_spec else False
        shared_dir = role.strip().lower() in ("advisor", "reviewer") or is_judge
        params: dict[str, Any] = {
            "tool": "create_worker",
            "role": role,
            "label": label,
            "agent": agent,
            "model": slug,
            "effort": effort,
            "fast": fast_val,
            "shared_working_dir": shared_dir,
        }
        provider_id = role_spec.get("provider_id") or resolve_cindy_provider(slug, cfg.get("cindy_providers", {}))
        if provider_id:
            params["provider_id"] = str(provider_id)
        return {
            "slug": slug,
            "vendor": vendor,
            "effort": effort,
            "dispatch": "cindy-orca-worker",
            "harness_params": params,
            "note": "start_team -> list_workers (reuse matching label) -> list_available_models (confirm provider_id/model if remote) -> create_worker -> send_to_worker (wait for auto-report, never poll)",
        }

    if harness == "dsh":
        return {
            "slug": slug,
            "vendor": vendor,
            "effort": effort,
            "dispatch": "native-subagent",
            "harness_params": {"model": slug, "effort": effort, "wire_api": meta.get("wire_api", "openai-completions")},
        }

    if harness in ("claude", "zcode"):
        if is_judge and cfg.get("magpie_judge_bridge", True):
            return {
                "slug": slug,
                "vendor": vendor,
                "effort": effort,
                "dispatch": "magpie-gateway-judge",
                "command": f'python3 ~/.cosmos/cosmos-models.py judge --model "{slug}" --prompt-file <prompt_file>',
            }
        tier = "haiku" if role.strip().lower() in FAST_ROLES else "opus"
        return {
            "slug": slug,
            "vendor": vendor,
            "effort": effort,
            "dispatch": "native-tier-fallback",
            "harness_params": {"tool": "Agent", "model": tier, "effort": effort},
            "note": f"{harness} native Agent uses configured {tier} tier; use Cindy or Magpie gateway for cross-vendor {slug}",
        }

    if harness == "agy":
        if is_judge and cfg.get("magpie_judge_bridge", True):
            return {
                "slug": slug,
                "vendor": vendor,
                "effort": effort,
                "dispatch": "magpie-gateway-judge",
                "command": f'python3 ~/.cosmos/cosmos-models.py judge --model "{slug}" --prompt-file <prompt_file>',
            }
        tier = "flash" if role.strip().lower() in FAST_ROLES else "pro"
        return {
            "slug": slug,
            "vendor": vendor,
            "effort": effort,
            "dispatch": "native-tier-fallback",
            "harness_params": {"tool": "invoke_subagent", "Model": tier},
        }

    return {
        "slug": slug,
        "vendor": vendor,
        "effort": effort,
        "dispatch": "generic",
        "harness_params": {"model": slug, "effort": effort, "cindy_engine": cindy_engine},
    }


def render_models_toml(
    budget: str,
    use: list[str],
    fast: str,
    magpie_judge_bridge: bool = True,
    roles: dict[str, Any] | None = None,
    cindy_engines: dict[str, str] | None = None,
    role_efforts: dict[str, str] | None = None,
    cindy_providers: dict[str, str] | None = None,
    cindy_efforts: dict[str, list[str]] | None = None,
) -> str:
    lines = [
        "# Cosmos 多模型配置文件（随时编辑生效，所有多模型 Skill 动态读取此文件）",
        "# 查看本机 Magpie/Cindy 可用模型池：python3 ~/.cosmos/cosmos-models.py discover",
        "# 查看各角色最终生效路由：        python3 ~/.cosmos/cosmos-models.py status",
        "",
        f'budget = "{budget}"   # highest（默认：自动选各模型最高合法档位）| low | medium | high | xhigh | max | ultra',
        "",
        "# 你日常主力使用的模型列表（按优先级排序，可写完整 provider/model 或模型简称）：",
        "# 第 1 个默认承担核心编码与架构设计；前 3 个异构厂商自动组成 arena / interrogate 评审面板；",
        "# 与当前主对话不同厂商的模型自动担任 reviewer / advisor / cross_judge（三方尽量异厂商）。",
        "use = [",
    ]
    for item in use:
        lines.append(f'  "{item}",')
    lines.append("]")
    lines.append("")
    lines.append("# 轻量/高并发角色默认模型（可通过 [role_efforts] 单独调低 effort，未配则同样默认最高档）：")
    lines.append(f'fast = "{fast}"')
    lines.append("")
    lines.append("# 在单厂商宿主（如独立 Claude Code / AGY）跑只读异厂商盲评时，是否允许通过本机 Magpie 网关调用真异厂商模型：")
    lines.append(f"magpie_judge_bridge = {'true' if magpie_judge_bridge else 'false'}")
    lines.append("")
    lines.append("# [可选] 按具体角色单独覆盖模型（不写则全部从 use + fast 自动推导）：")
    lines.append("# 可选键：feature, refactoring, bug-fix, perf-issue, hillclimb, judgment,")
    lines.append("#        advisor, reviewer, arena_runners, cross_judge, interrogate_reviewers, swarm_workers, recall_miners")
    lines.append("[roles]")
    subtables: list[tuple[str, dict[str, Any]]] = []
    for rk, rv in (roles or {}).items():
        if isinstance(rv, dict):
            subtables.append((rk, rv))
        elif isinstance(rv, list):
            arr = ", ".join(f'"{x}"' for x in rv)
            lines.append(f'"{rk}" = [{arr}]')
        else:
            lines.append(f'"{rk}" = "{rv}"')
    for rk, rv in subtables:
        lines.append("")
        lines.append(f"[roles.{rk}]")
        for sk, sv in rv.items():
            if isinstance(sv, bool):
                lines.append(f"{sk} = {'true' if sv else 'false'}")
            else:
                lines.append(f'{sk} = "{sv}"')
    lines.append("")
    lines.append("# [可选] 按角色单独覆盖 effort（未配置的全部沿用上方全局 budget，默认 highest）：")
    lines.append('# 示例：advisor = "medium", swarm_workers = "low"')
    lines.append("[role_efforts]")
    for rk, rv in (role_efforts or {}).items():
        lines.append(f'"{rk}" = "{rv}"')
    lines.append("")
    lines.append("# Cindy 多引擎自动挂接规则（将 provider/model 映射到 Cindy 的 claude-code | codex | pi | acp 引擎）：")
    lines.append("[cindy.engines]")
    ce = cindy_engines or DEFAULT_CINDY_ENGINES
    for pat, eng in ce.items():
        lines.append(f'"{pat}" = "{eng}"')
    if cindy_providers:
        lines.append("")
        lines.append("# Cindy 插件/ACP 引擎必需的 provider_id 映射（按顺序匹配）：")
        lines.append("[cindy.providers]")
        for pat, prov in cindy_providers.items():
            lines.append(f'"{pat}" = "{prov}"')
    if cindy_efforts:
        lines.append("")
        lines.append("# Cindy 插件/ACP 模型合法 effort 档位（防止 budget = highest 落到模型不支持的档位）：")
        lines.append("[cindy.efforts]")
        for pat, effs in cindy_efforts.items():
            arr = ", ".join(f'"{e}"' for e in effs)
            lines.append(f'"{pat}" = [{arr}]')
    lines.append("")
    return "\n".join(lines)


def call_magpie_judge(
    home: Path,
    slug: str,
    effort: str | None,
    prompt_text: str,
    system_text: str | None,
    catalog: dict[str, dict[str, Any]],
) -> str:
    base_url, headers = read_magpie_gateway_auth(home)
    meta = catalog.get(slug, {})
    wire = meta.get("wire_api", "openai-completions")
    req_headers = {"Content-Type": "application/json", **headers}

    def post_json(url: str, payload: dict[str, Any], extra_hdr: dict[str, str] | None = None) -> dict[str, Any]:
        hdrs = {**req_headers, **(extra_hdr or {})}
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=hdrs,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=180) as resp:
            return json.loads(resp.read().decode("utf-8"))

    if wire == "anthropic-messages":
        payload: dict[str, Any] = {
            "model": slug,
            "max_tokens": 4096,
            "messages": [{"role": "user", "content": prompt_text}],
        }
        if system_text:
            payload["system"] = system_text
        res = post_json(
            f"{base_url}/v1/messages",
            payload,
            {"anthropic-version": "2023-06-01", "x-api-key": headers.get("Authorization", "").replace("Bearer ", "")},
        )
        parts = [b.get("text", "") for b in res.get("content", []) if b.get("type") == "text"]
        return "\n".join(p for p in parts if p).strip()

    if wire == "openai-responses":
        model_for_req = slug[len("codex/") :] if slug.startswith("codex/") else slug
        inp = []
        if system_text:
            inp.append({"role": "developer", "content": system_text})
        inp.append({"role": "user", "content": prompt_text})
        payload = {"model": model_for_req, "input": inp}
        if effort:
            payload["reasoning"] = {"effort": effort}
        try:
            res = post_json(f"{base_url}/v1/responses", payload)
            out_texts: list[str] = []
            if isinstance(res.get("output_text"), str) and res["output_text"]:
                return res["output_text"].strip()
            for item in res.get("output", []):
                for c in item.get("content", []):
                    if c.get("type") in ("output_text", "text") and c.get("text"):
                        out_texts.append(c["text"])
            if out_texts:
                return "\n".join(out_texts).strip()
        except urllib.error.HTTPError:
            pass  # Fall through to /v1/chat/completions

    msgs = []
    if system_text:
        msgs.append({"role": "system", "content": system_text})
    msgs.append({"role": "user", "content": prompt_text})
    chat_payload: dict[str, Any] = {"model": slug, "messages": msgs}
    if effort:
        chat_payload["reasoning_effort"] = effort
    res = post_json(f"{base_url}/v1/chat/completions", chat_payload)
    choices = res.get("choices", [])
    if choices:
        return str(choices[0].get("message", {}).get("content", "")).strip()
    return json.dumps(res, ensure_ascii=False)


def suggest_initial_pool(catalog: dict[str, dict[str, Any]]) -> tuple[list[str], str]:
    """Pick a diverse multi-vendor starter shortlist from what actually exists on this machine."""
    visible = [m for m in catalog.values() if not m.get("hidden") and not m["slug"].startswith("auto/")]
    preferred_ReadOrder = [
        "codex/gpt-6.2-astra",
        "gpt-6.2-astra",
        "zcode/GLM-5.4",
        "zai/glm-5.3[1M]",
        "opencode-go/gemini-4-argon",
        "opencode-go/deepseek-v4-pro",
        "opencode-go/kimi-k3.1-pro",
        "opencode-go/grok-4.7",
    ]
    use: list[str] = []
    seen_vendors: set[str] = set()
    for cand in preferred_ReadOrder:
        if cand in catalog and not catalog[cand].get("hidden"):
            v = catalog[cand]["vendor"]
            if v not in seen_vendors and len(use) < 4:
                use.append(cand)
                seen_vendors.add(v)
    for m in visible:
        v = m["vendor"]
        if v not in ("inherit", "auto") and v not in seen_vendors and len(use) < 4:
            use.append(m["slug"])
            seen_vendors.add(v)

    fast_candidates = [
        "zcode/GLM-5.3-Flash",
        "zai/glm-5.3-flash[1M]",
        "opencode-go/deepseek-v4.1-flash",
    ]
    fast = next((c for c in fast_candidates if c in catalog), "")
    if not fast:
        flash_vis = [m["slug"] for m in visible if "flash" in m["slug"].lower() or "mini" in m["slug"].lower() or "luna" in m["slug"].lower()]
        fast = flash_vis[0] if flash_vis else (use[-1] if use else "inherit-parent")
    return use, fast


def cmd_discover(args: argparse.Namespace, home: Path) -> int:
    cfg = load_user_config(home)
    catalog = discover_catalog(home, cfg["cindy_engines"], cfg["cindy_providers"], cfg["cindy_efforts"])
    items = sorted(
        (m for m in catalog.values() if args.include_hidden or not m.get("hidden")),
        key=lambda x: (x["slug"].startswith("auto/"), x["vendor"], x["slug"]),
    )
    if args.json:
        print(json.dumps({"count": len(items), "models": items}, indent=2, ensure_ascii=False))
        return 0
    print(f"Discovered {len(items)} available models from Magpie / Cindy / local harnesses:")
    print(f"{'SLUG':<34} {'VENDOR':<10} {'WIRE API':<20} {'CINDY':<12} {'EFFORTS'}")
    print("-" * 102)
    for m in items:
        eff_str = ",".join(m.get("efforts") or []) or "-"
        print(f"{m['slug']:<34} {m['vendor']:<10} {m['wire_api']:<20} {m['cindy_engine']:<12} {eff_str}")
    return 0


def cmd_resolve(args: argparse.Namespace, home: Path) -> int:
    harness = detect_active_harness(args.harness)
    cfg = load_user_config(home)
    catalog = discover_catalog(home, cfg["cindy_engines"], cfg["cindy_providers"], cfg["cindy_efforts"])
    if not cfg["use"]:
        cfg["use"], auto_fast = suggest_initial_pool(catalog)
        if not cfg["fast"]:
            cfg["fast"] = auto_fast
    parent_model = detect_parent_model(home, harness, args.parent_model)
    parent_vendor = infer_vendor(parent_model)
    slugs, role_delta = derive_role_models(args.role, cfg, catalog, parent_vendor)
    total_delta = role_delta + args.delta
    role_budget = resolve_role_effort_target(args.role, cfg)
    is_fast = args.role.strip().lower() in FAST_ROLES

    targets = []
    for s in slugs:
        effs = resolve_cindy_efforts(s, cfg["cindy_efforts"]) or catalog.get(s, {}).get("efforts", [])
        eff = snap_effort(role_budget, total_delta, effs, prefer_lower=is_fast)
        targets.append(format_harness_target(s, eff, harness, args.role, cfg, catalog))

    out = {
        "role": args.role,
        "harness": harness,
        "budget": role_budget,
        "parent_model": parent_model,
        "parent_vendor": parent_vendor,
        "config_path": cfg["config_path"],
        "targets": targets,
    }
    if args.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        for idx, t in enumerate(targets, 1):
            print(f"[{idx}] slug={t['slug']} vendor={t['vendor']} effort={t.get('effort')} dispatch={t['dispatch']}")
            if "harness_params" in t:
                print(f"    params={json.dumps(t['harness_params'], ensure_ascii=False)}")
            if "command" in t:
                print(f"    command={t['command']}")
    return 0


def cmd_status(args: argparse.Namespace, home: Path) -> int:
    harness = detect_active_harness(args.harness)
    cfg = load_user_config(home)
    catalog = discover_catalog(home, cfg["cindy_engines"], cfg["cindy_providers"], cfg["cindy_efforts"])
    effective_use = [match_catalog_slug(x, catalog) for x in cfg["use"]]
    effective_fast = match_catalog_slug(cfg["fast"], catalog) if cfg["fast"] else ""
    if not effective_use:
        effective_use, effective_fast = suggest_initial_pool(catalog)
        cfg = {**cfg, "use": effective_use, "fast": effective_fast}

    parent_model = detect_parent_model(home, harness, args.parent_model)
    parent_vendor = infer_vendor(parent_model)

    sample_roles = [
        "feature",
        "bug-fix",
        "advisor",
        "reviewer",
        "arena_runners",
        "cross_judge",
        "interrogate_reviewers",
        "swarm_workers",
        "recall_miners",
    ]
    rows = {}
    for r in sample_roles:
        slugs, r_delta = derive_role_models(r, cfg, catalog, parent_vendor)
        is_fast = r in FAST_ROLES
        r_budget = resolve_role_effort_target(r, cfg)
        rows[r] = [
            {
                "slug": s,
                "vendor": infer_vendor(s),
                "effort": snap_effort(
                    r_budget,
                    r_delta,
                    resolve_cindy_efforts(s, cfg["cindy_efforts"]) or catalog.get(s, {}).get("efforts", []),
                    prefer_lower=is_fast,
                ),
                "cindy_engine": normalize_cindy_agent(
                    get_role_spec(r, cfg).get("agent"),
                    s,
                    cfg["cindy_engines"],
                    catalog.get(s),
                ),
                "provider_id": get_role_spec(r, cfg).get("provider_id")
                or resolve_cindy_provider(s, cfg["cindy_providers"]),
            }
            for s in slugs
        ]

    if args.json:
        print(json.dumps({"config": cfg, "parent_vendor": parent_vendor, "resolved_roles": rows}, indent=2, ensure_ascii=False))
        return 0

    state_str = "present" if cfg["exists"] else "not yet created (showing auto-detected Magpie defaults)"
    print(f"Config file:   {cfg['config_path']} ({state_str})")
    print(f"Budget:        {cfg['budget']}")
    print(f"Parent model:  {parent_model} (vendor={parent_vendor})")
    print(f"Shortlist use: {', '.join(effective_use)}")
    print(f"Fast model:    {effective_fast}")
    print(f"Judge bridge:  {'enabled (Magpie 127.0.0.1:3425)' if cfg['magpie_judge_bridge'] else 'disabled (native only)'}")
    print("\nDerived Role Assignments:")
    for r, items in rows.items():
        desc = ", ".join(
            f"{x['slug']} (vendor={x['vendor']}, effort={x['effort']}, cindy={x['cindy_engine']}"
            + (f", provider={x['provider_id']}" if x.get("provider_id") else "")
            + ")"
            for x in items
        )
        print(f"  {r:<23} -> {desc}")
    return 0


def cmd_init_or_set(args: argparse.Namespace, home: Path) -> int:
    cfg = load_user_config(home)
    catalog = discover_catalog(home, cfg["cindy_engines"], cfg["cindy_providers"], cfg["cindy_efforts"])
    def_use, def_fast = suggest_initial_pool(catalog)

    budget = args.budget or cfg["budget"] or "highest"
    if args.use is not None:
        raw_use = [x.strip() for x in args.use.split(",") if x.strip()]
        use = [match_catalog_slug(x, catalog) for x in raw_use]
    else:
        use = [match_catalog_slug(x, catalog) for x in cfg["use"]] if cfg["use"] else def_use

    if args.fast is not None:
        fast = match_catalog_slug(args.fast.strip(), catalog)
    else:
        fast = match_catalog_slug(cfg["fast"], catalog) if cfg["fast"] else def_fast

    bridge = cfg["magpie_judge_bridge"]
    if args.magpie_judge_bridge is not None:
        bridge = args.magpie_judge_bridge == "true"

    roles = dict(cfg["roles"])
    for item in args.role or []:
        if "=" not in item:
            print(f"error: --role expects key=val, got {item!r}", file=sys.stderr)
            return 2
        rk, rv = item.split("=", 1)
        rk = rk.strip()
        rv = rv.strip()
        if not rv or rv == "default":
            roles.pop(rk, None)
        elif "," in rv:
            roles[rk] = [match_catalog_slug(x.strip(), catalog) for x in rv.split(",") if x.strip()]
        else:
            roles[rk] = match_catalog_slug(rv, catalog)

    role_efforts = dict(cfg["role_efforts"])
    for item in args.role_effort or []:
        if "=" not in item:
            print(f"error: --role-effort expects role=level, got {item!r}", file=sys.stderr)
            return 2
        rk, rv = item.split("=", 1)
        rk = rk.strip()
        rv = rv.strip()
        if not rv or rv == "default":
            role_efforts.pop(rk, None)
        else:
            role_efforts[rk] = rv

    toml_path = home / ".cosmos" / "models.toml"
    toml_path.parent.mkdir(parents=True, exist_ok=True)
    content = render_models_toml(
        budget,
        use,
        fast,
        bridge,
        roles,
        cfg["cindy_engines"],
        role_efforts,
        cfg["cindy_providers"],
        cfg["cindy_efforts"],
    )
    toml_path.write_text(content, encoding="utf-8")
    print(f"Wrote {toml_path}")
    print(f"  budget = {budget}")
    print(f"  use    = {use}")
    print(f"  fast   = {fast}")
    return 0


def cmd_judge(args: argparse.Namespace, home: Path) -> int:
    harness = detect_active_harness(args.harness)
    cfg = load_user_config(home)
    catalog = discover_catalog(home, cfg["cindy_engines"], cfg["cindy_providers"], cfg["cindy_efforts"])
    if not cfg["use"]:
        cfg["use"], cfg["fast"] = suggest_initial_pool(catalog)
    parent_model = detect_parent_model(home, harness, args.parent_model)
    parent_vendor = infer_vendor(parent_model)
    target_role = args.role or "cross_judge"

    if args.model:
        chosen = match_catalog_slug(args.model, catalog)
    else:
        judges, _ = derive_role_models(target_role, cfg, catalog, parent_vendor)
        chosen = judges[0] if judges else "inherit-parent"

    if chosen in ("inherit-parent", "auto"):
        print("error: no concrete cross-vendor model configured in ~/.cosmos/models.toml", file=sys.stderr)
        return 1

    prompt_text = Path(args.prompt_file).read_text(encoding="utf-8") if args.prompt_file != "-" else sys.stdin.read()
    role_budget = resolve_role_effort_target(target_role, cfg)
    effort = snap_effort(role_budget, 0, catalog.get(chosen, {}).get("efforts", []))
    reply = call_magpie_judge(home, chosen, effort, prompt_text, args.system, catalog)
    print(f"reviewed by {chosen} (role={target_role}, vendor={infer_vendor(chosen)}, effort={effort}, via=magpie-gateway)\n")
    print(reply)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Cosmos dynamic multi-model resolver (Magpie + Cindy aware)")
    p.add_argument("--home", default=os.environ.get("HOME") or str(Path.home()), help="Override HOME directory")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_disc = sub.add_parser("discover", help="List available models discovered from Magpie, Cindy, and harnesses")
    p_disc.add_argument("--include-hidden", action="store_true", help="Include models hidden in Magpie settings")
    p_disc.add_argument("--json", action="store_true")

    p_stat = sub.add_parser("status", help="Show active ~/.cosmos/models.toml and derived per-role models")
    p_stat.add_argument("--harness", default="auto", choices=["auto", "codex", "claude", "zcode", "cindy", "dsh", "agy"])
    p_stat.add_argument("--parent-model", default=None)
    p_stat.add_argument("--json", action="store_true")

    p_res = sub.add_parser("resolve", help="Resolve concrete model(s) and harness params for a role")
    p_res.add_argument("--role", required=True, help="Role name (e.g. feature, bug-fix, arena_runners, cross_judge, swarm_workers, recall_miners)")
    p_res.add_argument("--harness", default="auto", choices=["auto", "codex", "claude", "zcode", "cindy", "dsh", "agy"])
    p_res.add_argument("--parent-model", default=None)
    p_res.add_argument("--delta", type=int, default=0, help="Effort step delta (-2..+1)")
    p_res.add_argument("--json", action="store_true")

    p_set = sub.add_parser("set", help="Create or update ~/.cosmos/models.toml")
    p_set.add_argument("--budget", choices=["highest", "low", "medium", "high", "xhigh", "max", "ultra", "small", "large"])
    p_set.add_argument("--use", help="Comma-separated shortlist of preferred models (full provider/model or short name)")
    p_set.add_argument("--fast", help="Fast/cheap worker model")
    p_set.add_argument("--magpie-judge-bridge", choices=["true", "false"])
    p_set.add_argument("--role", action="append", help="Optional role override key=val (use key=default to clear)")
    p_set.add_argument("--role-effort", action="append", help="Optional per-role effort override role=level (use role=default to clear)")

    p_jdg = sub.add_parser("judge", help="Run a read-only cross-vendor judge call through local Magpie gateway")
    p_jdg.add_argument("--prompt-file", required=True, help="Path to prompt file (or '-' for stdin)")
    p_jdg.add_argument("--role", default="cross_judge", help="Target role (cross_judge, advisor, reviewer)")
    p_jdg.add_argument("--model", default=None, help="Explicit model override (default: derived from --role and parent_vendor)")
    p_jdg.add_argument("--parent-model", default=None, help="Parent model slug/family to guarantee vendor != parent_vendor")
    p_jdg.add_argument("--harness", default="auto")
    p_jdg.add_argument("--system", default="You are an independent, skeptical cross-vendor reviewer. Judge strictly from the provided artifact and rubric.")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    home = Path(args.home).expanduser().resolve()
    if args.cmd == "discover":
        return cmd_discover(args, home)
    if args.cmd == "status":
        return cmd_status(args, home)
    if args.cmd == "resolve":
        return cmd_resolve(args, home)
    if args.cmd == "set":
        return cmd_init_or_set(args, home)
    if args.cmd == "judge":
        return cmd_judge(args, home)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
