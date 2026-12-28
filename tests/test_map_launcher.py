"""Exercise the launcher against disposable local Git repositories only."""
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


LAUNCHER = Path(__file__).resolve().parents[1] / "skills/pr-review-map/scripts/map.py"
VERSION = re.search(r'^VERSION = "([^"]+)"$', LAUNCHER.read_text(), re.MULTILINE)[1]


@unittest.skipUnless(shutil.which("git"), "Git is required")
class MapLauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="map launcher ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source źródło"
        self.source.mkdir()
        (self.source / "bin").mkdir()
        (self.source / ".gitignore").write_text("__pycache__/\n*.pyc\n.DS_Store\n", encoding="utf-8")
        (self.source / "VERSION").write_text(VERSION + "\n", encoding="utf-8")
        (self.source / "bin/pr-review-map").write_text(
            "import json, os, sys\n"
            "print(json.dumps([os.getcwd(), sys.argv[1:]], ensure_ascii=False))\n"
            "raise SystemExit(int(os.environ.get('FIXTURE_EXIT', '0')))\n",
            encoding="utf-8",
        )
        self.run_git("init", "-q")
        self.run_git("add", ".")
        self.run_git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                     "commit", "-qm", "fixture")
        self.sha = self.run_git("rev-parse", "HEAD").strip()
        self.launcher = self.root / "map.py"
        self.pin(self.sha)
        self.data = self.root / "dane użytkownika"
        self.env = {**os.environ, "XDG_DATA_HOME": str(self.data)}
        self.release = self.data / "pr-review-map/releases" / self.sha

    def run_git(self, *args):
        return subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", *args], cwd=self.source,
            text=True, capture_output=True, check=True,
        ).stdout

    def pin(self, sha):
        content = LAUNCHER.read_text(encoding="utf-8")
        content, count = re.subn(r'^REVISION = "[0-9a-f]{40}"$', f'REVISION = "{sha}"',
                                 content, count=1, flags=re.MULTILINE)
        self.assertEqual(count, 1)
        self.launcher.write_text(content, encoding="utf-8")

    def run_map(self, *args, **env):
        return subprocess.run(
            [sys.executable, "-B", str(self.launcher), *map(str, args)],
            cwd=self.root, env={**self.env, **env}, text=True, capture_output=True,
        )

    def install(self):
        result = self.run_map("install", "--source", self.source)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(self.release))

    def test_install_root_passthrough_and_offline_rerun(self):
        missing = self.run_map("root")
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("install", missing.stderr)
        self.install()
        shutil.rmtree(self.source)
        again = self.run_map("install", "--source", self.source)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertEqual(self.run_map("root").stdout.strip(), str(self.release))
        result = self.run_map("review", "zażółć gęślą", "--flag", FIXTURE_EXIT="23")
        self.assertEqual(result.returncode, 23, result.stderr)
        self.assertEqual(json.loads(result.stdout), [str(self.root.resolve()), ["review", "zażółć gęślą", "--flag"]])

    def test_missing_revision_leaves_no_release(self):
        bad = "f" * 40
        self.pin(bad)
        result = self.run_map("install", "--source", self.source)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.release.parent / bad).exists())
        self.assertEqual(list(self.release.parent.iterdir()), [])

    def test_wrong_version_and_missing_entrypoint_are_not_published(self):
        (self.source / "VERSION").write_text("wrong-version\n", encoding="utf-8")
        self.run_git("add", ".")
        self.run_git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                     "commit", "-qm", "wrong version")
        self.pin(self.run_git("rev-parse", "HEAD").strip())
        result = self.run_map("install", "--source", self.source)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("VERSION", result.stderr)
        (self.source / "VERSION").write_text(VERSION + "\n", encoding="utf-8")
        (self.source / "bin/pr-review-map").unlink()
        self.run_git("add", "-A")
        self.run_git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                     "commit", "-qm", "missing entrypoint")
        self.pin(self.run_git("rev-parse", "HEAD").strip())
        result = self.run_map("install", "--source", self.source)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("incomplete", result.stderr)
        self.assertEqual(list(self.release.parent.iterdir()), [])

    def test_existing_unrelated_or_modified_release_is_never_replaced(self):
        self.release.mkdir(parents=True)
        marker = self.release / "unrelated.txt"
        marker.write_text("keep", encoding="utf-8")
        result = self.run_map("install", "--source", self.source)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(marker.read_text(), "keep")
        shutil.rmtree(self.release)
        self.install()
        (self.release / "VERSION").write_text("1.0.1\n", encoding="utf-8")
        self.assertNotEqual(self.run_map("root").returncode, 0)
        self.assertNotEqual(self.run_map("install", "--source", self.source).returncode, 0)
        self.assertEqual((self.release / "VERSION").read_text(), "1.0.1\n")

    def test_linked_release_is_not_followed(self):
        self.release.parent.mkdir(parents=True)
        self.release.symlink_to(self.source, target_is_directory=True)
        result = self.run_map("install", "--source", self.source)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.release.is_symlink())
        self.assertTrue((self.source / "VERSION").is_file())

    def test_ignored_disposable_caches_do_not_block_but_source_changes_do(self):
        self.install()
        cache = self.release / "bin" / "__pycache__"
        cache.mkdir()
        (cache / "module.cpython-311.pyc").write_bytes(b"disposable")
        (self.release / ".DS_Store").write_bytes(b"disposable")
        self.assertEqual(self.run_map("root").returncode, 0)
        self.assertEqual(self.run_map("anything").returncode, 0)
        (cache / "unexpected.py").write_text("print('unexpected')", encoding="utf-8")
        self.assertNotEqual(self.run_map("root").returncode, 0)
        (cache / "unexpected.py").unlink()
        (self.release / "bin/pr-review-map").write_text("changed", encoding="utf-8")
        self.assertNotEqual(self.run_map("root").returncode, 0)

    def test_untracked_changes_are_not_executed(self):
        self.install()
        (self.release / "extra.py").write_text("unexpected", encoding="utf-8")
        result = self.run_map("anything")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("local changes", result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
