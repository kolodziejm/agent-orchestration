import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

ROOT = Path(__file__).resolve().parents[1]
ROUTING = ROOT / "policy" / "routing.toml"
PROFILES = ROOT / "profiles"
GENERATE = ROOT / "harnesses" / "antigravity" / "generate.py"


def load_toml(path: Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def load_generate_module():
    spec = importlib.util.spec_from_file_location("antigravity_generate", GENERATE)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load generate module from {GENERATE}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def expected_tools(config: dict) -> list[str]:
    tools = ["read_file", "search_web"]
    if config.get("bash") != "deny":
        tools.extend(["run_command", "manage_task"])
    if config["edit"] == "allow":
        tools.extend(["edit_file", "write_file"])
    return tools


def build_temp_repo(destination: Path) -> Path:
    for name in ("harnesses", "policy", "profiles"):
        shutil.copytree(ROOT / name, destination / name)
    return destination


class AntigravityGenerateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.routing = load_toml(ROUTING)
        cls.roles = cls.routing["roles"]
        cls.profile = load_toml(PROFILES / "archive" / "antigravity.toml")

    def test_profile_declares_harness_and_native_vision(self):
        self.assertEqual(self.profile.get("harness"), "antigravity")
        self.assertTrue(self.profile.get("capabilities", {}).get("native_vision"))
        self.assertFalse(self.profile.get("capabilities", {}).get("primary_installable"))

    def test_generator_produces_valid_plugin_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            result = subprocess.run(
                [sys.executable, str(GENERATE), "--output", str(output)],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            plugin = json.loads((output / "plugin.json").read_text())
            self.assertEqual(plugin["name"], "agent-orchestration")
            self.assertTrue((output / "rules" / "AGENTS.md").is_file())
            self.assertTrue((output / "_shared" / "control-plane.md").is_file())

            manifest = json.loads((output / "manifest.json").read_text())
            self.assertEqual(manifest["format_version"], 1)
            self.assertEqual(set(manifest["roles"]), set(self.roles))
            self.assertEqual(manifest["profiles"], ["antigravity"])
            self.assertFalse(manifest["control_plane"])

            for role, config in self.roles.items():
                agent_path = output / "agents" / f"{role}.md"
                self.assertTrue(agent_path.is_file(), role)
                content = agent_path.read_text()
                self.assertEqual(content.count("---"), 2, role)
                body = content.split("---", 2)[2]
                self.assertEqual(body.strip(), "", role)
                self.assertIn(f"name: {json.dumps(role)}", content)
                self.assertIn("subagent: true", content)
                self.assertIn("mainAgent: false", content)
                self.assertIn(f"model: {self.profile['models'][role]['model']}", content)
                self.assertIn(f"tools: {json.dumps(expected_tools(config))}", content)
                if yaml is not None:
                    parsed = yaml.safe_load(content.split("---", 2)[1])
                    self.assertEqual(parsed["name"], role)
                    self.assertEqual(parsed["description"], config["description"])
                    self.assertEqual(parsed["tools"], expected_tools(config))
                    self.assertTrue(parsed["subagent"])
                    self.assertFalse(parsed["mainAgent"])

    def test_generator_rejects_repository_root_as_output(self):
        result = subprocess.run(
            [sys.executable, str(GENERATE), "--output", str(ROOT)],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Refusing unsafe output path", result.stderr)

    def test_generator_rejects_bash_deny_on_non_readonly_role(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = build_temp_repo(Path(directory) / "repo")
            policy = repo / "policy" / "routing.toml"
            policy.write_text(policy.read_text().replace('bash = "ask"', 'bash = "deny"'))
            output = Path(directory) / "output"
            result = subprocess.run(
                [sys.executable, str(repo / "harnesses" / "antigravity" / "generate.py"), "--output", str(output)],
                cwd=repo,
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("cannot enforce bash = deny", result.stderr)
            self.assertFalse(output.exists())

    def test_tools_for_rejects_unknown_edit_permission(self):
        module = load_generate_module()
        with self.assertRaisesRegex(SystemExit, "edit permission"):
            module.tools_for({"edit": "ask", "bash": "allow"}, native_vision=True)


if __name__ == "__main__":
    unittest.main()
