"""Contracts for batched implementation, stable-delivery gates, and scoped review."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def normalized(path: Path) -> str:
    return " ".join(path.read_text().split())


class SharedOrchestrationPolicyTests(unittest.TestCase):
    def test_delegation_batches_scope_work_reuses_sessions_and_gates_stable_delivery(self):
        """This test will fail when shared policy splits scope work, restarts sessions, or gates unstable writers."""
        policy = normalized(ROOT / "policy/orchestration.md")
        for phrase in (
            "combines scope-specific investigation, implementation, and targeted tests",
            "Reuse the original implementer session",
            "Collect and deduplicate findings",
            "disjoint files and scopes",
            "once per stable delivery",
            "after all writers stop",
            "Do not run full gates while writers are active or after each individual fix",
            "Revalidate once after all fix writers stop",
            "The first implementation and its validation are round 1",
            "a fix and its re-validation are round 2",
            "stop and ask the user",
        ):
            self.assertIn(phrase, policy)
        self.assertNotIn("once per round", policy)

    def test_review_runs_once_then_targets_changes_without_waiving_blocking_failures(self):
        """This test will fail when policy reviews after full gates, restarts full review per fix, or weakens blocking/release rules."""
        policy = normalized(ROOT / "policy/orchestration.md")
        for phrase in (
            "initial independent review once per deliverable on the pinned raw diff, before full gates",
            "batch them, recheck only the changed behavior, regressions, and affected claims, then run full gates once on the stable delivery",
            "revalidate after validation repairs",
            "Do not restart the full review after fixes; run a new full review only when the user explicitly asks",
            "Review is read-only and never authorizes fixes",
            "In authorized implementation work, genuine blocking failures are fixed and rechecked within the existing retry and escalation rules; otherwise report them as blockers; release and merge rules are unchanged",
        ):
            self.assertIn(phrase, policy)
        self.assertNotIn("independent review once per deliverable on the stable candidate", policy)
        self.assertLess(
            policy.index("initial independent review once per deliverable on the pinned raw diff"),
            policy.index("run full gates once on the stable delivery"),
        )

    def test_hybrid_override_keeps_routing_concurrency_escalation_and_inherits_review_rules(self):
        """This test will fail when hybrid profile changes routing/concurrency/escalation, loses stable gates, or duplicates shared batching/review rules."""
        policy = normalized(ROOT / "profiles/opencode-openai-deepseek.md")
        for phrase in (
            "Default to `worker`",
            "Aim for roughly 90% of implementation tasks over time. This is a target, never a quota.",
            "at most 6 active `worker` sessions and at most 1 active `worker-complex` session",
            "Parallelize only independent tasks with disjoint writes",
            "both DeepSeek attempts",
            "one Astra repair",
            "current diff",
            "one sentence",
            "stop and ask the user",
            "Keep targeted tests with the implementer. Have `validator` run full checks once per stable delivery after all writers stop.",
            "After a first implementation failure return the findings to the same worker for one correction and revalidate after the correction.",
        ):
            self.assertIn(phrase, policy)
        self.assertNotIn("once per deliverable per round", policy)
        self.assertNotIn("Collect and deduplicate findings", policy)
        self.assertNotIn("Do not restart the full review", policy)

    def test_role_descriptions_carry_combined_assignments_stable_gates_and_scoped_review(self):
        """This test will fail when canonical role prompts drift from batched implementation and review semantics."""
        with (ROOT / "policy/routing.toml").open("rb") as handle:
            roles = tomllib.load(handle)["roles"]
        for role in ("worker", "worker-complex"):
            description = roles[role]["description"]
            self.assertIn("investigation, implementation, and targeted tests", description)
            self.assertIn("one session", description)
            self.assertIn("reusing that session for fixes", description)
        self.assertIn(
            "once per stable delivery after all writers stop",
            roles["validator"]["description"],
        )
        self.assertIn("once per deliverable", roles["reviewer"]["description"])
        self.assertIn(
            "changed behavior, regressions, and affected claims",
            roles["reviewer"]["description"],
        )
        self.assertIn(
            "explicitly asks for a new full review",
            roles["reviewer"]["description"],
        )
        self.assertIn(
            "implementation assignments include their own scope investigation",
            roles["explorer"]["description"],
        )

    def test_hybrid_generated_worker_descriptions_keep_concurrency_and_add_batched_work(self):
        """This test will fail when generated OpenCode hybrid worker prompts drop concurrency or batch semantics."""
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "opencode"
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "harnesses/opencode/generate.py"),
                    "--output",
                    str(out),
                ],
                cwd=ROOT,
                check=True,
                capture_output=True,
            )
            config = json.loads(
                (out / "profiles/opencode-openai-deepseek/t3.json").read_text()
            )
        worker = config["agents"]["worker"]["description"]
        complex_worker = config["agents"]["worker-complex"]["description"]
        self.assertIn(
            "investigation, implementation and targeted tests in one assignment",
            worker,
        )
        self.assertIn("reuses the session for fixes", worker)
        self.assertIn("Up to six independent workers", worker)
        self.assertIn("One at a time", complex_worker)
        self.assertIn(
            "investigation, implementation and targeted tests in one assignment",
            complex_worker,
        )
        self.assertIn("reuses the session for fixes", complex_worker)


class ReviewTriageFollowUpContractTests(unittest.TestCase):
    def test_follow_up_review_is_scoped_unless_full_review_is_explicitly_requested(self):
        """This test will fail when push follow-ups regress to a full review or lose standalone and posting gates."""
        skill = normalized(ROOT / "skills/review-triage/SKILL.md")
        for phrase in (
            "A first review still follows the full workflow.",
            "For a follow-up push, check only changed behavior, regressions, affected and new findings unless the user explicitly requests a new full review.",
            "Match each earlier finding to the new results by file and defect, not by line number",
            "## 6. Post (only when the user asks)",
            "If the user has not asked to post, only report the fixed, open, and new findings.",
        ):
            self.assertIn(phrase, skill)
        self.assertNotIn("Review the new head commit as in steps 1–4", skill)


class ReviewMapSkillContractTests(unittest.TestCase):
    def setUp(self):
        self.skill = normalized(ROOT / "skills/pr-review-map/SKILL.md")

    def test_combined_jobs_review_the_raw_diff_before_stable_gates_and_generate_final_map_once(self):
        """This test will fail when combined jobs gate before review, generate intermediate maps, or mutate standalone maps."""
        for phrase in (
            "after edits and targeted tests settle",
            "initial independent diff review once per deliverable on the pinned raw diff, before full gates",
            "If fixes are authorized, batch them, recheck only their impacted changes, then run full gates once on the stable delivery",
            "revalidate after validation repairs",
            "Generate and import the final graph, diffs and map once after stable validation with the actual gate status",
            "never make an intermediate map",
            "Standalone maps stay read-only",
            "never change source, worktrees, commits, PRs, or fixes",
            "review alone never authorizes fixes",
        ):
            self.assertIn(phrase, self.skill)
        self.assertNotIn("full project gates have run on it", self.skill)
        self.assertNotIn("wait for the stable candidate", self.skill)
        self.assertLess(
            self.skill.index("initial independent diff review once per deliverable on the pinned raw diff, before full gates"),
            self.skill.index("recheck only their impacted changes"),
        )
        self.assertLess(
            self.skill.index("recheck only their impacted changes"),
            self.skill.index("run full gates once on the stable delivery"),
        )
        self.assertLess(
            self.skill.index("run full gates once on the stable delivery"),
            self.skill.index("Generate and import the final graph, diffs and map once after stable validation with the actual gate status"),
        )

    def test_recheck_preserves_strict_import_remedies_and_independence(self):
        """This test will fail when skill drops --require-verification, remedies, or independent reviewers/verifiers."""
        for phrase in (
            "Run one independent diff review per deliverable, in a fresh context separate from the author",
            "Never restart the full review; run a new full review only when the user explicitly asks",
            "Subsequent review is limited to changed behavior, regressions and affected claims",
            "independent verification agents",
            "Keep review and verification independent of the author",
            "verification prompts and suggested-fix remedies",
            "Use `--mode review` for a peer and the original mode for a recheck. Fix missing results before import. Reserve non-strict imports for legacy or classic reports.",
            "--require-verification",
        ):
            self.assertIn(phrase, self.skill)

    def test_recheck_reuse_requires_current_pin_proof_and_full_id_coverage(self):
        """This test will fail when old evidence is relabeled, IDs/exclusions are dropped, or reuse bypasses fresh-check triggers."""
        for phrase in (
            "Account for every original ID and PR key, including past exclusions",
            "record a current outcome for each in `journey.v2.verificationHistory`",
            "never drop an ID or relabel an old result",
            "A recheck is targeted verification after the earlier independent review, not a new full review",
            "An explicit user recheck of a particular issue requires a fresh check within the requested scope",
            "reuse applicable earlier evidence for unaffected items and keep coverage",
            "An explicit recheck of everything requires fresh checks for every candidate, including ones whose prior evidence still looks fresh",
            "Reuse earlier evidence only when you verify it still applies on the current pins",
            "existing `method` and `evidence` fields",
            "explicit prior revision",
            "dependency or scope",
            "current-head checked delta",
            "the reason reuse applies",
            "applicability is uncertain",
            "prior proof was unverified",
            "assumptions or evidence are stale",
            "dependencies changed",
            "the requested recheck covers that item",
            "never just relabel old results by editing revisions",
        ):
            self.assertIn(phrase, self.skill)
        self.assertNotIn("An explicit user request to recheck requires fresh checks for every candidate", self.skill)


if __name__ == "__main__":
    unittest.main()
