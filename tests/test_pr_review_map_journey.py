"""Journey workspace normalization and evidence-reference checks."""

import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/pr-review-map/scripts/scenarios.py"
spec = importlib.util.spec_from_file_location("review_journey_scenarios", SCRIPT)
scenarios = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scenarios)


class JourneyDataTests(unittest.TestCase):
    def setUp(self):
        self.graph = {
            "prs": [
                {"key": "A", "name": "A #120", "title": "Add policy", "tip": "aaaaaaa",
                 "nodes": [{"id": "A1", "label": "policy.py", "path": "policy.py", "layer": "service",
                            "role": "Policy check", "attention": "risky"}]},
                {"key": "B", "name": "B #121", "title": "Use policy", "tip": "bbbbbbb",
                 "nodes": [{"id": "B1", "label": "view.ts", "path": "view.ts", "layer": "web",
                            "role": "View state"}]},
            ],
            "crossEdges": [{"from": "B1", "to": "A1", "kind": "import"}],
        }
        self.diffs = {
            "A1": [{"path": "policy.py", "diff": "@@ -1 +1 @@\n-old()\n+new()"}],
            "B1": [{"path": "view.ts", "diff": "@@ -1 +1 @@\n-old()\n+new()"}],
        }
        sample = lambda name, before, after: [{"title": name, "input": "A sample request.",
                                               "before": before, "after": after}]
        self.data = {
            "overview": "The policy now reaches the view.",
            "journey": {"prs": {
                "B": {"short": "Use policy", "group": "Web", "goal": "Reflect policy state.",
                      "fit": "The view consumes the service result.", "before": "The view assumes access.",
                      "after": "The view displays the returned state.", "focus": ["Check the response mapping."],
                      "evidence": "The patch reads the policy response.", "source": "Inferred from the patch",
                      "layers": [{"file": "B:view.ts", "label": "View", "detail": "Maps response to UI."}],
                      "tests": [], "examples": sample("Allowed", "No state is shown.", "The state is visible.")},
                "A": {"short": "Add policy", "group": "Service", "goal": "Check access.",
                      "fit": "The service is the source of the decision.", "before": "No policy check.",
                      "after": "The request is checked.", "focus": ["Check the denial path."],
                      "evidence": "The patch adds a policy check.", "source": "Inferred from the patch",
                      "layers": [{"file": "A:policy.py", "label": "Policy", "detail": "Checks access."}],
                      "tests": [], "examples": sample("Denied", "Request proceeds.", "Request is denied.")},
            }},
            "stories": [{"title": "Open a protected view", "summary": "The view follows the policy.",
                         "why": "Keep the result consistent.", "rows": [["Access", "Assumed", "Checked"]],
                         "group": "Access", "short": "Protected view", "examples": [["A", 0]],
                         "steps": [{"label": "Check access", "title": "Run policy", "body": "Return a decision.",
                                    "ref": "A:policy.py", "line": 1},
                                   {"label": "Show state", "title": "Render decision", "body": "Use the result.",
                                    "ref": "B:view.ts", "line": 1}], "tests": []}],
            "review": [{"id": "risk-1", "kind": "Risk", "level": "Medium", "type": "Technical",
                        "when": "Before merge", "title": "Missing denial state", "body": "The denied response may be hidden.",
                        "ref": "A:policy.py", "line": 1, "stories": [0], "recommendation": "Test denied access.",
                        "why": "The service now denies requests.", "effort": "Low", "codeChange": "Add a test.",
                        "verify": "Send a denied request.", "alternatives": [],
                        "examples": [{"title": "Denied", "input": "The policy denies the request.",
                                      "result": "The view stays protected.", "takeaway": "Confirm the result reaches the UI."}]}],
        }

    def prepare(self, mode="self"):
        return scenarios.prepare(self.data, self.graph, self.diffs, "Access review", "access-review", mode)

    def test_normalizes_pr_order_dependencies_files_and_examples_without_diff_copy(self):
        result = self.prepare()
        view = result["journey"]
        self.assertEqual([pr["id"] for pr in view["prs"]], ["B", "A"])
        self.assertEqual(view["prs"][0]["name"], "B #121")
        self.assertEqual(view["prs"][0]["depends"], ["A"])
        self.assertEqual(view["prs"][0]["intent"]["layers"][0]["file"], "B:view.ts")
        self.assertNotIn("diff", view["files"][0])
        self.assertEqual(view["stories"][0]["examples"], [["A", 0]])
        self.assertEqual(view["findings"][0]["file"], "A:policy.py")
        scenarios.validate_embedded(result, self.graph, self.diffs)

    def test_rejects_unknown_pr_anchor_wrong_pr_layer_and_missing_examples(self):
        self.data["journey"]["prs"]["C"] = self.data["journey"]["prs"]["A"]
        with self.assertRaisesRegex(ValueError, "journey.prs"):
            self.prepare()
        del self.data["journey"]["prs"]["C"]
        self.data["journey"]["prs"]["A"]["layers"][0]["file"] = "B:view.ts"
        with self.assertRaisesRegex(ValueError, "belong to PR A"):
            self.prepare()
        self.data["journey"]["prs"]["A"]["layers"][0]["file"] = "A:policy.py"
        self.data["review"][0]["examples"] = []
        with self.assertRaisesRegex(ValueError, r"review\[0\].examples"):
            self.prepare()

    def test_peer_claim_anchor_must_be_changed_and_peer_is_optional(self):
        self.assertIsNone(self.prepare("review")["journey"]["peer"])
        self.data["journey"]["peer"] = {
            "author": "reviewer", "repo": "owner/repo", "base": "main", "head": "feature",
            "url": "https://github.com/owner/repo/pull/121", "status": "Open",
            "description": "A peer PR.", "recommendation": "Comment", "reason": "Check the policy.",
            "claims": [{"claim": "The policy is checked.", "status": "Verified", "evidence": "A changed line.",
                        "file": "A:policy.py", "line": 1}],
            "discussion": [],
        }
        with self.assertRaisesRegex(ValueError, "only valid with --mode review"):
            self.prepare("self")
        self.assertEqual(self.prepare("review")["journey"]["peer"]["claims"][0]["file"], "A:policy.py")
        self.data["journey"]["peer"]["claims"][0]["line"] = 2
        with self.assertRaisesRegex(ValueError, "changed new line"):
            self.prepare("review")


if __name__ == "__main__":
    unittest.main()
