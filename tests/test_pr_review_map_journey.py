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


    def add_v2(self):
        for pr in self.graph["prs"]:
            pr["base"] = "0123456"
        model = {
            "revisions": {"A": "0123456..aaaaaaa", "B": "0123456..bbbbbbb"},
            "checks": [{"story": 0, "step": 0, "rule": "Deny access", "status": "passed",
                        "command": "test denial", "before": "Allowed", "after": "Denied",
                        "evidence": "Regression test"}],
            "cases": [{"story": 0, "input": "Denied", "before": "Visible", "after": "Hidden",
                       "steps": [0, 0, 1]}],
            "release": {"flag": "guard", "rules": [
                {"story": 0, "step": 1, "present": ["B"], "absent": ["A"], "enabled": True,
                 "level": "block", "reason": "Missing service"}]},
        }
        self.data["journey"]["v2"] = model
        return model

    def test_assessment_checks_provenance_and_anchors(self):
        model = self.add_v2()
        decision = dict(ref="A:policy.py", line=1, title="Policy", action="keep",
                        requirement="Deny", cost="Extra call", alternative="Inline", tradeoff="Duplication")
        review = dict(status="partial", reviewer="Separate agent", coverage="Service only", findingIds=["risk-1"])
        model["assessment"] = dict(revisions=model["revisions"].copy(), scope="Deny", complexity=[decision],
                                   independent=review)
        record = dict(pr="A", base="0123456" + "0"*33, tip="a"*40, kind="api", prior="failed", current="passed")
        model["checks"][0]["capture"] = record
        for mode in ("self", "review"):
            view = self.prepare(mode)
            scenarios.validate_embedded(view, self.graph, self.diffs, mode)
            self.assertEqual(view["journey"]["v2"]["assessment"]["complexity"][0]["side"], "new")
        for obj, change in (
            (review, dict(status="unavailable")), (review, dict(findingIds=["unknown"])),
            (review, dict(findingIds=["risk-1", "risk-1"])), (decision, dict(line=2)),
            (decision, dict(action="maybe")), (model["assessment"], dict(revisions={})),
            (record, dict(pr="B")), (record, dict(tip="c"*40)), (record, dict(current="failed")),
            (record, dict(images=["not a PNG", "abc"])), (record, dict(images=[])),
        ):
            original = obj.copy()
            obj.update(change)
            with self.assertRaises(ValueError):
                self.prepare()
            obj.clear()
            obj.update(original)
        model["assessment"]["independent"] = dict(status="unavailable", coverage="No reviewer", findingIds=[])
        self.assertEqual(self.prepare()["journey"]["v2"]["assessment"]["independent"]["status"], "unavailable")

    def test_v2_stale_base_or_tip_invalidates_evidence(self):
        self.add_v2()
        view = self.prepare("review")
        self.assertEqual(view["journey"]["outdated"], [])
        scenarios.validate_embedded(view, self.graph, self.diffs, "review")
        self.graph["prs"][1]["base"] = "deadbee"
        self.graph["prs"][0]["tip"] = "badcafe"
        with self.assertRaises(ValueError):
            scenarios.validate_embedded(view, self.graph, self.diffs, "review")
        fresh = self.prepare()
        self.assertEqual(fresh["journey"]["outdated"], ["A", "B"])
        scenarios.validate_embedded(fresh, self.graph, self.diffs)

    def test_v2_rejects_bad_conditions_and_unsubstantiated_results(self):
        for change in (
            lambda m: m["checks"][0].pop("command"),
            lambda m: m["checks"][0].update(status="unverified"),
            lambda m: m["cases"][0].update(steps=[False]),
            lambda m: m["cases"][0].update(story=-1),
            lambda m: m["cases"][0].update(steps=[2]),
            lambda m: m["revisions"].pop("B"),
            lambda m: m["release"]["rules"][0].update(present=["missing"]),
            lambda m: m["release"]["rules"][0].update(absent=["B"]),
            lambda m: m["release"]["rules"][0].update(enabled="false"),
            lambda m: m["release"]["rules"][0].update(script="alert(1)"),
            lambda m: m["release"].pop("flag"),
        ):
            change(self.add_v2())
            with self.assertRaisesRegex(ValueError, "journey.v2"):
                self.prepare()

    def test_v2_eight_pr_stack_preserves_cross_repo_edges_and_retries(self):
        from copy import deepcopy
        model = self.add_v2()
        for key in "CDEFGH":
            pr = deepcopy(self.graph["prs"][1])
            pr.update(key=key, name=key, repo="frontend")
            pr["nodes"][0]["id"] = key + "1"
            self.graph["prs"].append(pr)
            self.diffs[key + "1"] = self.diffs["B1"]
            intent = deepcopy(self.data["journey"]["prs"]["B"])
            intent["layers"][0]["file"] = key + ":view.ts"
            self.data["journey"]["prs"][key] = intent
            self.data["stories"][0]["steps"].append(
                dict(self.data["stories"][0]["steps"][1], ref=key + ":view.ts"))
            model["revisions"][key] = "0123456..bbbbbbb"
        for key, dep in ["CB", "DB", "EC", "ED", "FD", "GE", "HG", "HF"]:
            self.graph["crossEdges"].append({"from": key + "1", "to": dep + "1"})
        payload = self.prepare()
        scenarios.validate_embedded(payload, self.graph, self.diffs)
        view = payload["journey"]
        self.assertEqual(len(view["prs"]), 8)
        self.assertEqual(sum(len(p["depends"]) for p in view["prs"]), 9)
        self.assertEqual(view["stories"][0]["steps"][-1]["file"], "H:view.ts")
        self.assertEqual(view["v2"]["cases"][0]["steps"], [0, 0, 1])



if __name__ == "__main__":
    unittest.main()
