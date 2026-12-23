"""Public CLI contracts for independent inputs and measured evidence."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOL = Path(__file__).resolve().parents[1] / "skills/pr-review-map/scripts/review_tools.py"


class ReviewToolsTests(unittest.TestCase):
    def test_pinned_inputs_and_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            repo.mkdir()

            def git(*args):
                return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

            def invoke(*args):
                return subprocess.run([sys.executable, "-B", TOOL, *args], capture_output=True, text=True)

            git("init", "-q")
            git("config", "user.name", "Reviewer")
            git("config", "user.email", "reviewer@example.invalid")
            pins = []
            for value in ("old", "new", "dirty"):
                (repo / "value").write_text(value)
                if value != "dirty":
                    git("add", "value")
                    git("commit", "-qm", "Excluded narrative")
                    pins.append(git("rev-parse", "HEAD"))
            rev = "..".join(pin[:8] for pin in pins)
            req = root / "requirements"
            req.write_text("Expected new")
            packet = root / "packet"
            result = invoke("packet", "--requirements", req, "--pr", "A", repo, rev, "--out", packet)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(sorted(f.name for f in packet.iterdir()), ["A.diff", "requirements.md", "revisions.json"])
            self.assertEqual((packet / "requirements.md").read_text(), req.read_text())
            self.assertEqual((packet / "A.diff").read_text().strip(), git("diff", *pins))
            src, dst = root / "input", root / "output"
            model = dict(revisions={"A": rev}, checks=[dict(story=0, step=0, status="unverified")])
            src.write_text(json.dumps(dict(journey=dict(v2=model), stories=[dict(steps=[dict(ref="A:value")])])))
            args = ["capture", "--repo", repo, "--scenarios", src, "--check", "0", "--kind", "database",
                    "--evidence", "Fixture", "--out", dst, "--", sys.executable, "-c"]
            for invalid in ("raise SystemExit(1)", "print('{}')", """print('{"status":"absent","observation":"n/a"}')"""):
                self.assertNotEqual(invoke(*args, invalid).returncode, 0)
                self.assertFalse(dst.exists())
            result = invoke(*args, "import json; v=open('value').read();"
                            "print(json.dumps(dict(status='passed' if v=='new' else 'failed',observation={'row':v})))")
            self.assertEqual(result.returncode, 0, result.stderr)
            check = json.loads(dst.read_text())["journey"]["v2"]["checks"][0]
            self.assertEqual([json.loads(check[k])["row"] for k in ("before", "after")], ["old", "new"])
            self.assertEqual(check["capture"], dict(base=pins[0], tip=pins[1], pr="A", kind="database",
                                                    prior="failed", current="passed"))
            self.assertEqual((repo / "value").read_text(), "dirty")
            self.assertNotEqual(invoke(*args, "print('{}')").returncode, 0)
