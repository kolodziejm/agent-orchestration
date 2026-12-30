"""Check the decision workflow reaches every skill-bearing harness."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTRUCTION_FILES = {
    "codex": "AGENTS.md",
    "claude-code": "CLAUDE.md",
    "opencode": "AGENTS.md",
    "pi": "AGENTS.md",
    "omp": "AGENTS.md",
    "antigravity": "rules/AGENTS.md",
}
DECISION_SKILLS = ("spec-brief", "planned-change-report", "pr-review-map")


class SpecDecisionDistributionTests(unittest.TestCase):
    def test_generated_bundles_carry_policy_and_all_decision_skills(self):
        policy = (ROOT / "policy/orchestration.md").read_text()
        with tempfile.TemporaryDirectory() as directory:
            for harness, instruction_file in INSTRUCTION_FILES.items():
                with self.subTest(harness=harness):
                    output = Path(directory) / harness
                    result = subprocess.run(
                        [sys.executable, str(ROOT / "harnesses" / harness / "generate.py"),
                         "--output", str(output)],
                        cwd=ROOT, text=True, capture_output=True,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(policy, (output / instruction_file).read_text())
                    for skill in DECISION_SKILLS:
                        self.assertEqual(
                            (output / "skills" / skill / "SKILL.md").read_bytes(),
                            (ROOT / "skills" / skill / "SKILL.md").read_bytes(),
                            skill,
                        )

    def test_policy_separates_proposals_from_accepted_requirements(self):
        policy = (ROOT / "policy/orchestration.md").read_text().split("## Specs", 1)[1].split("## Visuals", 1)[0]
        for requirement in (
            "user's own brief", "proactively propose", "concrete example",
            "explicitly accepts", "only that part", "clickable prototype",
            "self review", "independent findings",
        ):
            with self.subTest(requirement=requirement):
                self.assertIn(requirement, policy)


if __name__ == "__main__":
    unittest.main()
