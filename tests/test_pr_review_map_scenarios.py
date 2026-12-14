"""CLI integration for the scenario workspace and the existing full report."""

import json
import tempfile
import unittest
from pathlib import Path

if __package__:
    from .test_pr_review_map import commit_files, embedded_json, git, run_script
else:
    from test_pr_review_map import commit_files, embedded_json, git, run_script


class ScenarioPipelineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        commit_files(self.repo, {"limit.py": "# Upload limit\nLIMIT = 1\n"}, "Initial limit")
        git(self.repo, "checkout", "-q", "-b", "feature")
        commit_files(self.repo, {"limit.py": "# Upload limit\nLIMIT = 2\n",
                                 "test_limit.py": "from limit import LIMIT\nassert LIMIT == 2\n"}, "Raise the limit")
        self.page = self.root / "review.html"
        self.input = self.root / "guided review.json"
        graph, diffs = self.root / "graphs.json", self.root / "diffs.json"
        pr = ("--pr", "A", str(self.repo), "main...feature")
        run_script("build_graph.py", "--out", str(graph), *pr)
        run_script("gen_diffs.py", "--graph", str(graph), "--out", str(diffs), "--strict", *pr)
        narrative = self.root / "narrative.html"
        narrative.write_text('<section id="brief"><h2>Brief</h2>Upload two files.</section>\n<!-- review-map:graph -->\n',
                             encoding="utf-8")
        self.args = ("--graph", str(graph), "--diffs", str(diffs), "--narrative", str(narrative),
                     "--title", "Upload limits", "--storage-key", "upload-review", "--out", str(self.page))
        self.scenarios = {
            "overview": "Uploads now accept two files. </script><!-- {{TITLE}}",
            "stories": [{
                "title": "Batch upload", "summary": "Select two files.", "why": "Avoid a second request.",
                "rows": [["Files", "One", "Two"]], "tests": ["A:test_limit.py"],
                "steps": [{"label": "Limit", "title": "Set the upload limit", "body": "Allow one more file.",
                           "ref": "A:limit.py", "line": 2}],
            }],
            "review": [{
                "id": "risk-1", "kind": "Risk", "level": "Low", "title": "More memory per upload",
                "body": "Two uploads may use twice the memory.", "ref": "A:limit.py", "side": "old", "line": 2,
                "stories": [0], "type": "Technical", "when": "Before merge", "recommendation": "Bound the request size.",
                "why": "The old limit allowed just one file.", "effort": "Low", "codeChange": "Add a guard.",
                "verify": "Send an oversized batch.",
            }],
        }
        self.write_scenarios()

    def write_scenarios(self):
        self.input.write_text(json.dumps(self.scenarios), encoding="utf-8")

    def build(self, target="local"):
        run_script("assemble.py", *self.args, "--scenarios", str(self.input), "--target", target)
        return self.page.read_text(encoding="utf-8")

    def test_both_targets_reuse_full_report_data_and_escape_authored_text(self):
        for target in ("artifact", "local"):
            with self.subTest(target=target):
                page = self.build(target)
                self.assertTrue(page.startswith("<title>" if target == "artifact" else "<!doctype html>"))
                self.assertEqual(page.count('id="graph-data"'), 1)
                self.assertEqual(page.count('id="diff-data"'), 1)
                self.assertIn('id="classic-report"', page)
                self.assertIn('id="scenario-host"', page)
                self.assertNotIn(self.scenarios["overview"], page)
                payload = embedded_json(page, "scenario-data")
                self.assertEqual(payload["overview"], self.scenarios["overview"])
                self.assertEqual(payload["title"], "Upload limits")
                self.assertEqual(payload["storageKey"], "upload-review")
                step = payload["stories"][0]["steps"][0]
                self.assertEqual(step["side"], "new")
                self.assertEqual(payload["review"][0]["side"], "old")
                diffs = embedded_json(page, "diff-data")
                self.assertEqual(diffs[step["node"]][step["index"]]["path"], "limit.py")
                test = payload["stories"][0]["tests"][0]
                self.assertEqual(diffs[test["node"]][test["index"]]["path"], "test_limit.py")
                self.assertIn("OK", run_script("validate.py", str(self.page)).stdout)

    def test_manifest_replays_authored_input_and_rejects_stale_line_without_overwriting_page(self):
        self.build()
        manifest = json.loads((self.root / "review-map.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["assemble"]["scenarios"], self.input.name)
        self.scenarios["overview"] = "Updated after review."
        self.write_scenarios()
        run_script("refresh.py", str(self.root), "--assemble-only")
        self.assertEqual(embedded_json(self.page.read_text(encoding="utf-8"), "scenario-data")["overview"],
                         self.scenarios["overview"])
        commit_files(self.repo, {"about.txt": "New file sorts first.\n"}, "Add context")
        run_script("refresh.py", str(self.root))
        page = self.page.read_text(encoding="utf-8")
        step = embedded_json(page, "scenario-data")["stories"][0]["steps"][0]
        self.assertEqual(embedded_json(page, "diff-data")[step["node"]][step["index"]]["path"], "limit.py")
        commit_files(self.repo, {"limit.py": "# Upload limit\nLIMIT = 1\n"}, "Restore old limit")
        failed = run_script("refresh.py", str(self.root), check=False)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("A:limit.py", failed.stdout + failed.stderr)
        self.assertEqual(self.page.read_text(encoding="utf-8"), page)

    def test_validate_rejects_tampered_anchor_and_classic_report_still_works(self):
        page = self.build()
        changed = page.replace('"ref":"A:limit.py"', '"ref":"A:missing.py"', 1)
        self.page.write_text(changed, encoding="utf-8")
        failed = run_script("validate.py", str(self.page), check=False)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("scenario-data", failed.stdout)
        run_script("assemble.py", *self.args)
        run_script("refresh.py", str(self.root), "--assemble-only")
        classic = self.page.read_text(encoding="utf-8")
        self.assertNotIn('id="scenario-data"', classic)
        self.assertNotIn('id="scenario-host"', classic)
        self.assertNotIn('id="classic-report"', classic)
        self.assertIn('<section id="brief">', classic)
