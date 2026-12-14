"""Contract tests for the authored scenario data and its embedded references."""

import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "skills/pr-review-map/scripts/scenarios.py"
spec = importlib.util.spec_from_file_location("review_scenarios", SCRIPT)
scenarios = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scenarios)


class ScenarioDataTests(unittest.TestCase):
    def setUp(self):
        self.graph = {"prs": [
            {"key": "A", "nodes": [{"id": "A8"}]},
            {"key": "B", "nodes": [{"id": "B3"}]},
        ]}
        self.diffs = {
            "A8": [
                {"path": "tests.py", "diff": "@@ -0,0 +1 @@\n+test()"},
                {"path": "src/a", "diff": (
                    "--- a/src/a\n+++ b/src/a\n@@ -3,2 +3,2 @@ fn\n context\n-old\n+new\n"
                    "@@ -13 +14,2 @@\n-another\n\\ No newline at end of file\n+one\n+two"
                )},
            ],
            "B3": [{"path": "src/a", "diff": "@@ -4 +4,0 @@\n-deleted"}],
        }
        self.step = {"ref": "A:src/a", "line": 15, "label": "Read", "title": "Open",
                     "body": "The reader now handles two values."}
        self.item = {
            "id": "risk-reader", "kind": "Risk", "level": "Medium", "type": "Technical",
            "when": "Before merge", "title": "Missing value", "body": "A value may be absent.",
            "ref": "B:src/a", "side": "old", "line": 4, "stories": [0],
            "recommendation": "Handle missing values.", "why": "Older data may be incomplete.",
            "effort": "Low", "codeChange": "Reader", "verify": "Run the reader test.",
            "alternatives": [],
        }
        self.data = {
            "overview": "Reading data", "review": [self.item],
            "stories": [{"title": "Read", "summary": "Read both values.",
                         "rows": [["Values", "One", "Two"]], "why": "A new input format.",
                         "steps": [self.step], "tests": ["A:tests.py"]}],
        }

    def prepare(self):
        return scenarios.prepare(self.data, self.graph, self.diffs, "Report", "store")

    def test_grouped_file_and_removed_side_resolve_per_pr(self):
        result = self.prepare()
        step = result["stories"][0]["steps"][0]
        self.assertEqual((step["node"], step["index"], step["side"]), ("A8", 1, "new"))
        self.assertEqual(result["stories"][0]["tests"][0]["index"], 0)
        self.assertEqual(result["review"][0]["node"], "B3")
        scenarios.validate_embedded(result, self.graph, self.diffs)
        self.diffs["A8"].reverse()
        with self.assertRaisesRegex(ValueError, "does not match"):
            scenarios.validate_embedded(result, self.graph, self.diffs)
        self.assertEqual(self.prepare()["stories"][0]["steps"][0]["index"], 0)

    def test_missing_or_unrelated_code_cannot_be_used_as_evidence(self):
        for ref, line in [("A:src/a", 3), ("B:src/a", 4), ("A:missing", 1),
                          ("A:src/a", True), ("A:src/a", -1), ("A:src/a", 16)]:
            with self.subTest(ref=ref, line=line), self.assertRaisesRegex(ValueError, "steps"):
                self.step.update(ref=ref, line=line)
                self.prepare()

    def test_empty_review_and_absent_verification(self):
        self.data["review"] = []
        self.assertEqual(self.prepare()["verification"], [])

    def test_cross_cutting_finding_belongs_to_the_full_review(self):
        self.item["stories"] = []
        self.assertEqual(self.prepare()["review"][0]["stories"], [])

    def test_invalid_decisions_do_not_overwrite_state(self):
        for patch in ({"stories": [-1]}, {"stories": [True]}, {"type": "Insufficient evidence"},
                      {"recommendation": ""}, {"when": "Whenever"}, {"id": "../other"},
                      {"alternatives": [{"action": self.item["recommendation"],
                                         "tradeoff": "Same", "verify": "Same"}]}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.data["review"] = [dict(self.item, **patch)]
                self.prepare()
        self.data["review"] = [self.item, self.item]
        with self.assertRaisesRegex(ValueError, "unique"):
            self.prepare()

    def test_insufficient_evidence_is_valid_without_recommendation(self):
        self.item.update(type="Insufficient evidence", recommendation="", kind="Decision", level="")
        self.assertEqual(self.prepare()["review"][0]["recommendation"], "")
