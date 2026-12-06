from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALL_SH = ROOT / "scripts" / "install.sh"


class InstallShTest(unittest.TestCase):
    def _run_install(self, home: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(INSTALL_SH), "--home", str(home), *args],
            cwd=str(ROOT),
            text=True,
            capture_output=True,
            check=True,
        )

    def test_six_harness_layout_and_anti_duplication(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            # Pre-seed an existing non-cosmos policy in ~/.dsh/AGENTS.md and a foreign skill in ~/.zcode/skills/podwise
            (home / ".dsh").mkdir(parents=True)
            foreign_dsh = home / ".dsh" / "AGENTS.md"
            foreign_dsh.write_text("# user custom dsh rules\n", encoding="utf-8")

            # Pre-seed foreign skill in ~/.zcode/skills/podwise and foreign agent in ~/.zcode/agents/vision-tester.md
            podwise = home / ".zcode" / "skills" / "podwise"
            podwise.mkdir(parents=True)
            vision_agent = home / ".zcode" / "agents" / "vision-tester.md"
            vision_agent.parent.mkdir(parents=True, exist_ok=True)
            vision_agent.write_text("# foreign agent\n", encoding="utf-8")

            # Also plant a stale cosmos link inside ~/.zcode/skills/cosmos-mode & ~/.codex/skills/cosmos-mode
            (home / ".zcode" / "skills" / "cosmos-mode").symlink_to(ROOT / "skills" / "cosmos-mode")
            (home / ".codex" / "skills").mkdir(parents=True)
            (home / ".codex" / "skills" / "cosmos-mode").symlink_to(ROOT / "skills" / "cosmos-mode")

            res = self._run_install(home)
            self.assertEqual(len(list((ROOT / "skills").glob("*/SKILL.md"))), 33)
            self.assertIn("Installed 33 skills and 2 agents", res.stdout)

            shared = list((home / ".agents" / "skills").iterdir())
            claude = list((home / ".claude" / "skills").iterdir())
            agy = list((home / ".gemini" / "config" / "plugins" / "cosmos" / "skills").iterdir())
            self.assertEqual(len(shared), 33)
            self.assertEqual(len(claude), 33)
            self.assertEqual(len(agy), 33)

            # Verify agents installed into Claude Code, ZCode, and AGY plugin while preserving foreign agent
            self.assertEqual(len(list((home / ".claude" / "agents").iterdir())), 2)
            self.assertEqual(len(list((home / ".gemini" / "config" / "plugins" / "cosmos" / "agents").iterdir())), 2)
            self.assertTrue((home / ".zcode" / "agents" / "cosmos-agent.md").is_symlink())
            self.assertTrue((home / ".zcode" / "agents" / "comment-sicko.md").is_symlink())
            self.assertTrue((home / ".cosmos" / "cosmos-models.py").is_symlink())
            self.assertTrue(vision_agent.is_file())

            # ZCode and Codex skill dirs must NOT retain cosmos links (prevent double load), while preserving podwise
            self.assertTrue(podwise.is_dir())
            self.assertFalse((home / ".zcode" / "skills" / "cosmos-mode").exists())
            self.assertFalse((home / ".codex" / "skills" / "cosmos-mode").exists())

            # Policy files installed where absent, preserved where foreign
            self.assertIn("# cosmos:managed-policy", (home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8"))
            self.assertIn("# cosmos:managed-policy", (home / ".codex" / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertIn("# cosmos:managed-policy", (home / ".zcode" / "AGENTS.md").read_text(encoding="utf-8"))
            self.assertEqual(foreign_dsh.read_text(encoding="utf-8"), "# user custom dsh rules\n")

            # AGY plugin manifest check (must only use official AGY top-level fields)
            manifest = json.loads((home / ".gemini" / "config" / "plugins" / "cosmos" / "plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["name"], "cosmos")
            self.assertEqual(manifest["displayName"], "Cosmos")
            self.assertNotIn("skillsDir", manifest)
            self.assertNotIn("rulesDir", manifest)

            # Idempotent uninstall removes cosmos-managed files/links while leaving foreign files intact
            self._run_install(home, "--uninstall")
            self.assertEqual(list((home / ".agents" / "skills").iterdir()), [])
            self.assertEqual(list((home / ".claude" / "skills").iterdir()), [])
            self.assertEqual(list((home / ".claude" / "agents").iterdir()), [])
            self.assertFalse((home / ".zcode" / "agents" / "cosmos-agent.md").exists())
            self.assertFalse((home / ".cosmos" / "cosmos-models.py").exists())
            self.assertTrue(vision_agent.is_file())
            self.assertFalse((home / ".gemini" / "config" / "plugins" / "cosmos").exists())
            self.assertFalse((home / ".claude" / "CLAUDE.md").exists())
            self.assertTrue(podwise.is_dir())
            self.assertEqual(foreign_dsh.read_text(encoding="utf-8"), "# user custom dsh rules\n")

    def test_skip_claude_skills_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self._run_install(home, "--skip-claude-skills", "--skills-only")
            self.assertEqual(len(list((home / ".agents" / "skills").iterdir())), 33)
            self.assertFalse((home / ".claude" / "skills").exists())
            self.assertFalse((home / ".claude" / "CLAUDE.md").exists())
            self.assertTrue((home / ".gemini" / "config" / "plugins" / "cosmos" / "plugin.json").exists())


if __name__ == "__main__":
    unittest.main()
