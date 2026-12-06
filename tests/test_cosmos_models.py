from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("cosmos_models", ROOT / "scripts" / "cosmos-models.py")
assert SPEC and SPEC.loader
cm = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cm)


class CosmosModelsTest(unittest.TestCase):
    def _seed_fake_home(self, home: Path) -> None:
        (home / ".codex").mkdir(parents=True)
        (home / ".config" / "magpie").mkdir(parents=True)
        (home / ".dsh").mkdir(parents=True)
        (home / ".claude").mkdir(parents=True)

        # Fake Magpie catalog with diverse vendors & distinct effort ladders
        catalog = {
            "models": [
                {
                    "slug": "codex/gpt-6.2-astra",
                    "default_reasoning_level": "low",
                    "supported_reasoning_levels": [{"effort": e} for e in ["low", "medium", "high", "xhigh", "max", "ultra"]],
                },
                {
                    "slug": "zcode/GLM-5.4",
                    "default_reasoning_level": "ultra",
                    "supported_reasoning_levels": [{"effort": e} for e in ["low", "high", "max", "ultra"]],
                },
                {
                    "slug": "zcode/GLM-5.3-Flash",
                    "default_reasoning_level": "ultra",
                    "supported_reasoning_levels": [{"effort": e} for e in ["low", "high", "max", "ultra"]],
                },
                {
                    "slug": "opencode-go/gemini-4-argon",
                    "default_reasoning_level": "ultra",
                    "supported_reasoning_levels": [{"effort": e} for e in ["low", "medium", "high", "ultra"]],
                },
                {
                    "slug": "opencode-go/deepseek-v4-pro",
                    "default_reasoning_level": "ultra",
                    "supported_reasoning_levels": [{"effort": e} for e in ["high", "max", "ultra"]],
                },
                {
                    "slug": "auto/hidden-model",
                    "supported_reasoning_levels": [],
                },
            ]
        }
        (home / ".codex" / "magpie-desktop-models.json").write_text(json.dumps(catalog), encoding="utf-8")
        (home / ".config" / "magpie" / "settings.json").write_text(
            json.dumps({"hiddenModels": {"codex": ["auto/hidden-model"], "claude": ["auto/hidden-model"]}}),
            encoding="utf-8",
        )
        (home / ".dsh" / "settings.yaml").write_text(
            "  providers:\n    magpie-anthropic:\n      models:\n        - id: zcode/GLM-5.4\n        - id: zcode/GLM-5.3-Flash\n",
            encoding="utf-8",
        )
        (home / ".claude" / "settings.json").write_text(
            json.dumps({"env": {"ANTHROPIC_MODEL": "glm-5.3[1M]"}}),
            encoding="utf-8",
        )

    def test_vendor_inference_strips_proxy_prefixes(self) -> None:
        self.assertEqual(cm.infer_vendor("opencode-go/gemini-4-argon"), "google")
        self.assertEqual(cm.infer_vendor("zcode/GLM-5.4"), "zhipu")
        self.assertEqual(cm.infer_vendor("zai/glm-5.3[1M]"), "zhipu")
        self.assertEqual(cm.infer_vendor("codex/gpt-6.2-astra"), "openai")
        self.assertEqual(cm.infer_vendor("kiro/claude-opus-5.5"), "anthropic")
        self.assertEqual(cm.infer_vendor("cursor/grok-4.7@500k"), "xai")

    def test_shortlist_auto_derives_roles_and_snaps_efforts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self._seed_fake_home(home)

            # Write config using short names ("gpt-6.2-astra,GLM-5.4,gemini-4-argon,deepseek-v4-pro")
            rc = cm.main([
                "--home", str(home),
                "set",
                "--budget", "high",
                "--use", "gpt-6.2-astra,GLM-5.4,gemini-4-argon,deepseek-v4-pro",
                "--fast", "GLM-5.3-Flash",
            ])
            self.assertEqual(rc, 0)

            cfg = cm.load_user_config(home)
            cat = cm.discover_catalog(home, cfg["cindy_engines"])
            self.assertIn("codex/gpt-6.2-astra", cfg["use"])
            self.assertEqual(cfg["fast"], "zcode/GLM-5.3-Flash")
            self.assertEqual(cat["zcode/GLM-5.4"]["wire_api"], "anthropic-messages")
            self.assertTrue(cat["auto/hidden-model"]["hidden"])

            # In Claude Code (parent = glm-5.3[1M] -> zhipu), cross_judge MUST exclude zcode/GLM-5.4 (also zhipu)!
            judges_zhipu, _ = cm.derive_role_models("cross_judge", cfg, cat, parent_vendor="zhipu")
            self.assertNotIn("zcode/GLM-5.4", judges_zhipu)
            self.assertEqual(judges_zhipu[0], "codex/gpt-6.2-astra")

            # In Codex (parent = openai), cross_judge MUST exclude codex/gpt-6.2-astra (openai)!
            judges_openai, _ = cm.derive_role_models("cross_judge", cfg, cat, parent_vendor="openai")
            self.assertNotIn("codex/gpt-6.2-astra", judges_openai)
            self.assertEqual(judges_openai[0], "zcode/GLM-5.4")

            # Effort snapping: GLM-5.4 supports ['low', 'high', 'max', 'ultra'], so budget="high" stays "high" (never drops to "low")
            eff = cm.snap_effort("high", 0, cat["zcode/GLM-5.4"]["efforts"])
            self.assertEqual(eff, "high")

            # Cindy Orca worker target check (must use create_worker schema and valid agent enum)
            t_cindy = cm.format_harness_target("opencode-go/gemini-4-argon", "ultra", "cindy", "advisor", cfg, cat)
            self.assertEqual(t_cindy["dispatch"], "cindy-orca-worker")
            self.assertEqual(t_cindy["harness_params"]["tool"], "create_worker")
            self.assertEqual(t_cindy["harness_params"]["agent"], "pi")
            self.assertEqual(t_cindy["harness_params"]["label"], "advisor")
            self.assertTrue(t_cindy["harness_params"]["shared_working_dir"])
            self.assertFalse(t_cindy["harness_params"]["fast"])

            # Claude single-vendor cross_judge uses magpie-gateway-judge when bridge enabled
            t_judge = cm.format_harness_target("opencode-go/gemini-4-argon", "high", "claude", "cross_judge", cfg, cat)
            self.assertEqual(t_judge["dispatch"], "magpie-gateway-judge")

    def test_highest_default_and_per_role_efforts_and_subtables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self._seed_fake_home(home)
            # Include a Codex model capped at xhigh (not ultra) to verify highest snapping per model
            cat_file = home / ".codex" / "magpie-desktop-models.json"
            cat_data = json.loads(cat_file.read_text(encoding="utf-8"))
            cat_data["models"].append(
                {
                    "slug": "codex/gpt-5.4-capped",
                    "supported_reasoning_levels": [{"effort": e} for e in ["low", "medium", "high", "xhigh"]],
                }
            )
            cat_file.write_text(json.dumps(cat_data), encoding="utf-8")

            rc = cm.main([
                "--home", str(home),
                "set",
                "--budget", "highest",
                "--use", "codex/gpt-6.2-astra,zcode/GLM-5.4,opencode-go/gemini-4-argon,opencode-go/deepseek-v4-pro",
                "--fast", "zcode/GLM-5.3-Flash",
                "--role-effort", "swarm_workers=low",
            ])
            self.assertEqual(rc, 0)

            toml_path = home / ".cosmos" / "models.toml"
            toml_path.write_text(
                toml_path.read_text(encoding="utf-8")
                + '\n[roles.advisor]\nmodel = "zcode/GLM-5.4"\neffort = "medium"\nagent = "claude"\nprovider_id = "remote-magpie"\nfast = false\n',
                encoding="utf-8",
            )

            cfg = cm.load_user_config(home)
            cat = cm.discover_catalog(home, cfg["cindy_engines"])

            # Global budget=highest picks each model's max legal effort (xhigh for capped, ultra for GLM-5.4)
            self.assertEqual(cm.snap_effort(cfg["budget"], 0, cat["codex/gpt-5.4-capped"]["efforts"]), "xhigh")
            self.assertEqual(cm.snap_effort(cfg["budget"], 0, cat["zcode/GLM-5.4"]["efforts"]), "ultra")

            # Unconfigured roles stay at highest effort (even fast roles like recall_miners!)
            recall_budget = cm.resolve_role_effort_target("recall_miners", cfg)
            self.assertEqual(recall_budget, "highest")
            self.assertEqual(cm.snap_effort(recall_budget, 0, cat["zcode/GLM-5.3-Flash"]["efforts"]), "ultra")

            # [role_efforts] overrides specific role cleanly
            swarm_budget = cm.resolve_role_effort_target("swarm_workers", cfg)
            self.assertEqual(swarm_budget, "low")
            self.assertEqual(cm.snap_effort(swarm_budget, 0, cat["zcode/GLM-5.3-Flash"]["efforts"]), "low")

            # [roles.advisor] subtable: normalizes "claude" -> "claude-code", preserves provider_id and medium effort
            adv_models, _ = cm.derive_role_models("advisor", cfg, cat, parent_vendor="openai")
            self.assertEqual(adv_models, ["zcode/GLM-5.4"])
            adv_budget = cm.resolve_role_effort_target("advisor", cfg)
            adv_eff = cm.snap_effort(adv_budget, 0, cat["zcode/GLM-5.4"]["efforts"])
            self.assertEqual(adv_eff, "high")  # GLM-5.4 supports low/high/max/ultra -> nearest >= medium is high
            t_adv = cm.format_harness_target(adv_models[0], adv_eff, "cindy", "advisor", cfg, cat)
            self.assertEqual(t_adv["harness_params"]["agent"], "claude-code")
            self.assertEqual(t_adv["harness_params"]["provider_id"], "remote-magpie")
            self.assertEqual(t_adv["harness_params"]["effort"], "high")

            # Without explicit [roles.advisor], advisor & reviewer automatically choose 3 distinct vendors when available
            cfg_auto = {**cfg, "roles": {}}
            rev_auto, _ = cm.derive_role_models("reviewer", cfg_auto, cat, parent_vendor="openai")
            adv_auto, _ = cm.derive_role_models("advisor", cfg_auto, cat, parent_vendor="openai")
            self.assertEqual(cm.infer_vendor(rev_auto[0]), "zhipu")
            self.assertEqual(cm.infer_vendor(adv_auto[0]), "google")

    def test_cindy_acp_providers_and_efforts_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self._seed_fake_home(home)
            toml_path = home / ".cosmos" / "models.toml"
            toml_path.parent.mkdir(parents=True, exist_ok=True)
            toml_path.write_text(
                '\n'.join([
                    'budget = "highest"',
                    'use = ["gemini-4-acp-demo", "zcode/GLM-5.4", "codex/gpt-6.2-astra"]',
                    'fast = "zcode/GLM-5.3-Flash"',
                    "",
                    "[cindy.engines]",
                    '"gemini-4-*" = "acp"',
                    '"opencode-go/*" = "pi"',
                    "",
                    "[cindy.providers]",
                    '"gemini-4-*" = "acp-plugin:demo:agy"',
                    "",
                    "[cindy.efforts]",
                    '"gemini-4-acp-demo" = ["low", "medium", "high", "xhigh"]',
                    '"zcode/GLM-5.4" = ["low", "high", "max"]',
                ])
                + "\n",
                encoding="utf-8",
            )

            cfg = cm.load_user_config(home)
            cat = cm.discover_catalog(home, cfg["cindy_engines"], cfg["cindy_providers"], cfg["cindy_efforts"])

            # User [cindy.engines] rule must win over DEFAULT_CINDY_ENGINES
            self.assertEqual(cm.resolve_cindy_engine("gemini-4-acp-demo", cfg["cindy_engines"]), "acp")
            self.assertEqual(cat["gemini-4-acp-demo"]["provider"], "acp-plugin:demo:agy")
            self.assertEqual(cat["gemini-4-acp-demo"]["wire_api"], "cindy-acp")

            # [cindy.efforts] caps highest effort per Cindy runtime (xhigh for demo, max instead of ultra for GLM-5.4)
            glm_effs = cm.resolve_cindy_efforts("zcode/GLM-5.4", cfg["cindy_efforts"])
            self.assertEqual(cm.snap_effort(cfg["budget"], 0, glm_effs), "max")

            demo_effs = cm.resolve_cindy_efforts("gemini-4-acp-demo", cfg["cindy_efforts"])
            demo_eff = cm.snap_effort(cfg["budget"], 0, demo_effs)
            self.assertEqual(demo_eff, "xhigh")

            t_cindy = cm.format_harness_target("gemini-4-acp-demo", demo_eff, "cindy", "feature", cfg, cat)
            self.assertEqual(t_cindy["dispatch"], "cindy-orca-worker")
            self.assertEqual(t_cindy["harness_params"]["agent"], "acp")
            self.assertEqual(t_cindy["harness_params"]["provider_id"], "acp-plugin:demo:agy")
            self.assertEqual(t_cindy["harness_params"]["effort"], "xhigh")


if __name__ == "__main__":
    unittest.main()
