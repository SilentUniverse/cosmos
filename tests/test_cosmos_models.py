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

            # Cindy multi-engine target check
            t_cindy = cm.format_harness_target("opencode-go/gemini-4-argon", "high", "cindy", "arena_runners", cfg, cat)
            self.assertEqual(t_cindy["dispatch"], "cindy-multi-engine")
            self.assertEqual(t_cindy["harness_params"]["engine"], "pi")

            # Claude single-vendor cross_judge uses magpie-gateway-judge when bridge enabled
            t_judge = cm.format_harness_target("opencode-go/gemini-4-argon", "high", "claude", "cross_judge", cfg, cat)
            self.assertEqual(t_judge["dispatch"], "magpie-gateway-judge")


if __name__ == "__main__":
    unittest.main()
