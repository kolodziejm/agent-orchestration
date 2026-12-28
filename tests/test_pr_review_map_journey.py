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

    def test_verification_evidence_links_and_legacy_compatibility(self):
        model = self.add_v2()
        original = self.prepare()
        self.assertNotIn("findingId", original["journey"]["v2"]["checks"][0])
        check = model["checks"][0]
        check.update(status="failed", findingId="risk-1", method="API probe",
                     next="Repeat the denial test in staging.", expected="Reject denied requests.")
        finding = self.data["review"][0]
        finding.update(evidenceMethod="API probe", evidenceDetail="Local fake service returned 200.")
        result = self.prepare()
        self.assertEqual(result["journey"]["v2"]["checks"][0]["findingId"], "risk-1")
        self.assertEqual(result["journey"]["findings"][0]["evidenceMethod"], "API probe")
        scenarios.validate_embedded(result, self.graph, self.diffs)
        for obj, field, invalid in ((check, "findingId", "missing"), (check, "method", ""),
                                    (check, "next", 2), (check, "expected", None),
                                    (finding, "evidenceMethod", []), (finding, "evidenceDetail", "")):
            previous = obj[field]
            obj[field] = invalid
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.prepare()
            obj[field] = previous

    def test_decision_guides_and_plans(self):
        model = self.add_v2()
        finding = self.data["review"][0]
        finding["alternatives"] = [dict(action="Use a server check", tradeoff="More work", verify="Test access")]
        guide = dict(question="Can a denied customer open the view?", request="Please check access before rendering.",
                     steps=["Deny the test account.", "Open the view."], expected="The view stays closed.",
                     status="Only the service was tested.", alternativeRequests=["Could the server enforce access?"],
                     timeline=[dict(label="Before", start="Day 1", end="Day 3", span=2),
                               dict(label="After", start="Day 2", end="Day 3", span=1)])
        plan = dict(surface="Mobile app", setup="Use a denied test account.",
                    steps=["Open the view."], expected="The view stays closed.",
                    evidence="Service test passed.", limit="The phone was not checked.")
        finding.update(reviewGuide=guide, verificationPlan=plan)
        check = model["checks"][0]
        check.update(status="unverified", findingId="risk-1", verificationPlan=plan)
        for field in ("command", "before", "after"):
            del check[field]
        self.graph["prs"][0]["repo"] = "owner/repo"
        self.graph["prs"][1]["repo"] = "/Users/private/repo"
        result = self.prepare()
        self.assertEqual(result["journey"]["findings"][0]["reviewGuide"], guide)
        self.assertEqual(result["journey"]["findings"][0]["verificationPlan"], plan)
        self.assertEqual(result["journey"]["v2"]["checks"][0]["verificationPlan"], plan)
        prs = {pr["id"]: pr for pr in result["journey"]["prs"]}
        self.assertEqual(prs["A"]["repo"], "owner/repo")
        self.assertEqual(prs["B"]["repo"], "")
        self.assertEqual(prs["A"]["head"], "aaaaaaa")
        scenarios.validate_embedded(result, self.graph, self.diffs)
        for obj, field, invalid in ((guide, "alternativeRequests", []), (guide, "steps", []),
                                    (guide, "question", ""), (guide["timeline"][0], "span", True),
                                    (guide["timeline"][0], "end", "Day 4"), (plan, "steps", [""]),
                                    (plan, "surface", None), (plan, "extra", "unexpected")):
            previous = obj.get(field)
            obj[field] = invalid
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.prepare()
            if previous is None:
                del obj[field]
            else:
                obj[field] = previous
        check.update(status="passed", command="test", before="Allowed", after="Denied")
        with self.assertRaisesRegex(ValueError, "unverified check"):
            self.prepare()

    def test_reader_relationships_and_legacy(self):
        model = self.add_v2()
        self.assertNotIn("reader", self.prepare()["journey"]["v2"])
        chapter = dict(story=0, pr="A", context="A customer opens a view.",
                       problem="Access must be checked.", change="The policy checks access.",
                       exampleTitle="Denied request", takeaway="The view stays closed.",
                       primary=0, steps=[0, 1],
                       timeline=[dict(label="Before", start="Day 1", end="Day 2", span=1),
                                 dict(label="After", start="Day 1", end="Day 3", span=2)])
        reader = dict(relations=[dict(kind="dependency", **{"from": "A", "to": "B"},
                                      reason="The view consumes the service policy.")], chapters=[chapter])
        model["reader"] = reader
        self.data["review"][0]["context"] = "A denied customer opens the view."
        result = self.prepare()
        self.assertEqual(result["journey"]["v2"]["reader"], reader)
        self.assertEqual(result["journey"]["findings"][0]["context"], self.data["review"][0]["context"])
        scenarios.validate_embedded(result, self.graph, self.diffs)
        for kind in ("feature", "conflict"):
            reader["relations"][0]["kind"] = kind
            self.prepare()
        reader["relations"][0]["kind"] = "dependency"
        for patch in (dict(from_="B"), dict(to="missing")):
            rel = reader["relations"][0]
            old = rel.copy()
            rel.update({"from": patch["from_"]} if "from_" in patch else patch)
            with self.assertRaises(ValueError):
                self.prepare()
            rel.clear()
            rel.update(old)
        reader["relations"] = []
        with self.assertRaisesRegex(ValueError, "graph edge"):
            self.prepare()
        self.graph["crossEdges"] = []
        with self.assertRaisesRegex(ValueError, "mixed PR"):
            self.prepare()
        reader["relations"] = [dict(kind="feature", **{"from": "A", "to": "B"}, reason="Shared access flow.")]
        self.prepare()
        for field, value in (("primary", 99), ("steps", [0]), ("pr", "missing"),
                             ("timeline", [dict(label="x", start="x", end="x", span=True)])):
            old = chapter[field]
            chapter[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.prepare()
            chapter[field] = old

    def test_reader_independent_and_single_pr(self):
        model = self.add_v2()
        self.graph["crossEdges"] = []
        story = self.data["stories"][0]
        second = dict(story, steps=[story["steps"][1]])
        story["steps"] = [story["steps"][0]]
        self.data["stories"].append(second)
        model["cases"][0]["steps"] = [0]
        model["cases"].append(dict(model["cases"][0], story=1))
        model.pop("release")
        chapter = dict(story=0, pr="A", context="Access", problem="Unknown access",
                       change="Check access", exampleTitle="Denied", takeaway="Denied", primary=0, steps=[0])
        model["reader"] = dict(relations=[], chapters=[chapter, dict(chapter, story=1, pr="B")])
        result = self.prepare()
        scenarios.validate_embedded(result, self.graph, self.diffs)
        chapter["findingId"] = "risk-1"
        chapter["findingComparison"] = [dict(label="Before", detail="Allowed"),
                                         dict(label="After", detail="Denied")]
        self.data["review"][0]["stories"] = [1]
        with self.assertRaisesRegex(ValueError, "does not belong"):
            self.prepare()
        self.data["review"][0]["stories"] = []
        self.prepare()
        self.data["review"][0]["ref"] = "B:view.ts"
        with self.assertRaisesRegex(ValueError, "anchor to a selected PR"):
            self.prepare()
        self.data["review"][0]["ref"] = "A:policy.py"
        chapter["findingComparison"][0]["detail"] = ""
        with self.assertRaisesRegex(ValueError, "nonempty string"):
            self.prepare()
        del chapter["findingComparison"]
        del chapter["findingId"]
        self.data["review"][0]["stories"] = [0]
        model["reader"]["chapters"][1]["story"] = 0
        with self.assertRaisesRegex(ValueError, "duplicate story"):
            self.prepare()

        # A single PR needs no relationship or additional story.
        self.graph["prs"].pop()
        self.data["journey"]["prs"].pop("B")
        self.data["stories"].pop()
        model["revisions"].pop("B")
        model["cases"].pop()
        model["release"] = {"rules": [{"story": 0, "step": 0, "present": ["A"], "level": "check", "reason": "Check access."}]}
        model["reader"]["chapters"].pop()
        self.data["review"] = []
        self.prepare()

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
