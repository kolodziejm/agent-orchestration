import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALL = ROOT / "harnesses" / "antigravity" / "install.py"


class AntigravityInstallTests(unittest.TestCase):
    def test_install_dry_run_install_and_idempotent_rerun(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "agent-orchestration"

            dry = subprocess.run(
                [sys.executable, str(INSTALL), "--target", str(target), "--dry-run"],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(dry.returncode, 0, dry.stderr)
            self.assertIn("DRY RUN:", dry.stdout)
            self.assertFalse(target.exists())

            first = subprocess.run(
                [sys.executable, str(INSTALL), "--target", str(target)],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertTrue((target / "plugin.json").is_file())
            self.assertTrue((target / "rules" / "AGENTS.md").is_file())
            self.assertTrue((target / "agents" / "worker.md").is_file())
            self.assertTrue((target / "skills" / "pr-review-map" / "SKILL.md").is_file())
            self.assertTrue((target / "skills" / "pr-review-map" / "scripts" / "map.py").is_file())
            self.assertTrue((target / ".agent-orchestration.manifest.json").is_file())

            # Preserves operator-authored content outside managed markers in rules/AGENTS.md.
            rules_path = target / "rules" / "AGENTS.md"
            rules_path.write_text("# Operator notes\n\n" + rules_path.read_text())

            second = subprocess.run(
                [sys.executable, str(INSTALL), "--target", str(target)],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("already synchronized", second.stdout)
            self.assertTrue(rules_path.read_text().startswith("# Operator notes\n\n"))

    def test_install_requires_adopt_on_existing_unmanaged_files(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "agent-orchestration"
            target.mkdir()
            (target / "plugin.json").write_text(json.dumps({"name": "custom"}))

            refused = subprocess.run(
                [sys.executable, str(INSTALL), "--target", str(target)],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("--adopt", refused.stderr)

            adopted = subprocess.run(
                [sys.executable, str(INSTALL), "--target", str(target), "--adopt"],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(adopted.returncode, 0, adopted.stderr)
            self.assertEqual(json.loads((target / "plugin.json").read_text())["name"], "agent-orchestration")


if __name__ == "__main__":
    unittest.main()
