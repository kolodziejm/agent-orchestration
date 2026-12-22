import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROFILES = ROOT / "profiles"


class ProfileControlPlaneTests(unittest.TestCase):
    def test_profiles_are_versioned_and_openai_control_plane_is_explicit(self):
        profiles = {}
        for path in PROFILES.glob("*.toml"):
            with path.open("rb") as handle:
                profiles[path.stem] = tomllib.load(handle)

        self.assertNotIn("pi", profiles)
        self.assertEqual(set(profiles), {"codex", "claude", "local", "opencode-openai-deepseek"})

        for name, profile in profiles.items():
            self.assertEqual(profile["version"], 1, name)
            control_plane = profile["control_plane"]
            self.assertEqual(set(control_plane), {"primary", "small_model", "builtins"}, name)
            self.assertEqual(set(control_plane["primary"]), {"model", "effort"}, name)
            self.assertIsInstance(control_plane["small_model"], str)
            self.assertEqual(set(control_plane["builtins"]), {"build", "plan"}, name)
            for builtin in control_plane["builtins"].values():
                self.assertEqual(set(builtin), {"model", "effort"}, name)
            supported = profile["capabilities"]["supported_variants"]
            expected_supported = (
                {"low", "high", "max"}
                if name in {"deepseek", "pi-glm", "dsh"}
                else {"low", "medium", "high", "max", "xhigh"}
            )
            if name in {"local"}:
                expected_supported = {"low"}
            self.assertEqual(set(supported), expected_supported, name)

        openai = profiles["opencode-openai-deepseek"]
        expected = {
            "primary": {"model": "openai/gpt-6.3-astra", "effort": "high"},
            "small_model": "openai/gpt-6-luna",
            "builtins": {
                "build": {"model": "openai/gpt-6.3-astra", "effort": "high"},
                "plan": {"model": "openai/gpt-6.3-astra", "effort": "high"},
            },
        }
        self.assertEqual(openai["control_plane"], expected)

        self.assertEqual(
            {
                role: (config["model"], config.get("variant"))
                for role, config in openai["models"].items()
            },
            {
                "worker": ("opencode-go/deepseek-v4.1-flash", "high"),
                "worker-complex": ("openai/gpt-6.3-astra", "high"),
                "debugger": ("openai/gpt-6.3-astra", "high"),
                "explorer": ("opencode-go/deepseek-v4.1-flash", "high"),
                "validator": ("opencode-go/deepseek-v4.1-flash", "high"),
                "planner": ("openai/gpt-6.3-astra", "high"),
                "reviewer": ("openai/gpt-6.3-astra", "medium"),
                "design-partner": ("openai/gpt-6-luna", "high"),
                "ux-critic": ("openai/gpt-6-luna", "high"),
            },
        )

    def test_generators_reject_a_profile_with_missing_control_plane_effort(self):
        """This test will fail when a generator silently ignores incomplete control-plane intent."""
        generators = (
            ROOT / "harnesses" / "opencode" / "generate.py",
            ROOT / "harnesses" / "codex" / "generate.py",
            ROOT / "harnesses" / "claude-code" / "generate.py",
            ROOT / "harnesses" / "antigravity" / "generate.py",
        )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            for name in ("harnesses", "policy", "profiles"):
                shutil.copytree(ROOT / name, repo / name)
            for profile_name in ("opencode-openai-deepseek", "codex", "claude", "archive/antigravity", "archive/dsh"):
                profile = repo / "profiles" / f"{profile_name}.toml"
                lines = profile.read_text().splitlines()
                lines.remove(next(line for line in lines if line.startswith("effort =")))
                profile.write_text("\n".join(lines) + "\n")

            for generator in generators:
                output = root / generator.parent.name
                command = [sys.executable, str(repo / generator.relative_to(ROOT)), "--output", str(output)]
                if generator.parent.name == "codex":
                    command.extend(["--profile", "codex"])
                result = subprocess.run(command, cwd=repo, text=True, capture_output=True)
                self.assertNotEqual(result.returncode, 0, generator)
                self.assertIn("control", result.stderr.lower(), generator)
                self.assertFalse(output.exists(), generator)

    def test_ci_validates_pull_requests_and_main_pushes_without_duplicate_pr_pushes(self):
        """This fails when a pull-request branch also receives a duplicate push check."""
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
        self.assertIn("on:\n  pull_request:\n  push:\n    branches:\n      - main\n", workflow)
        self.assertNotIn("on:\n  push:\n  pull_request:", workflow)

    def test_generators_reject_unsupported_effort_without_querying_provider_catalogs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            for name in ("harnesses", "policy", "profiles"):
                shutil.copytree(ROOT / name, repo / name)
            for profile_name in ("opencode-openai-deepseek", "codex", "claude", "archive/antigravity", "archive/dsh"):
                profile = repo / "profiles" / f"{profile_name}.toml"
                lines = profile.read_text().splitlines()
                for index, line in enumerate(lines):
                    if line.startswith("variant ="):
                        lines[index] = 'variant = "provider-catalog-only"'
                        break
                profile.write_text("\n".join(lines) + "\n")

            generators = (
                ("opencode", ["harnesses/opencode/generate.py"]),
                ("codex", ["harnesses/codex/generate.py", "--profile", "codex"]),
                ("claude-code", ["harnesses/claude-code/generate.py"]),
                ("antigravity", ["harnesses/antigravity/generate.py"]),
                ("dsh", ["harnesses/dsh/generate.py", "--profile", "dsh"]),
            )
            for name, args in generators:
                output = root / name
                result = subprocess.run(
                    [sys.executable, *args, "--output", str(output)],
                    cwd=repo,
                    text=True,
                    capture_output=True,
                )
                self.assertNotEqual(result.returncode, 0, name)
                self.assertIn("unsupported", result.stderr.lower(), name)
                self.assertFalse(output.exists(), name)

    def test_generators_reject_effort_not_declared_by_the_selected_profile(self):
        """This test will fail when generators trust an unverified profile effort declaration."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            for name in ("harnesses", "policy", "profiles"):
                shutil.copytree(ROOT / name, repo / name)
            profile = repo / "profiles" / "opencode-openai-deepseek.toml"
            lines = profile.read_text().replace(
                'supported_variants = ["low", "medium", "high", "max", "xhigh"]',
                'supported_variants = ["medium"]',
            )
            profile.write_text(lines)
            output = root / "output"
            result = subprocess.run(
                [
                    sys.executable,
                    str(repo / "harnesses" / "opencode" / "generate.py"),
                    "--output",
                    str(output),
                ],
                cwd=repo,
                text=True,
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("supported", result.stderr.lower())
            self.assertFalse(output.exists())



class T3ConfigTests(unittest.TestCase):
    def test_v2_models(self):
        from harnesses.opencode.t3_config import render
        for name in ("local", "opencode-openai-deepseek"):
            profile = tomllib.loads((PROFILES / (name + ".toml")).read_text())
            config = render({"model": profile["control_plane"]["primary"]["model"],
                             "agent": profile["models"]})
            self.assertEqual(len(config["agents"]), 9)
            self.assertEqual(config["agents"]["worker"]["model"],
                             "opencode-go/deepseek-v4.1-flash#high" if name != "local"
                             else profile["control_plane"]["primary"]["model"] + "#low")

    def test_t3_bundles_match_installed_config_renderer(self):
        from harnesses.opencode.t3_config import render

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "opencode"
            subprocess.run([sys.executable, str(ROOT / "harnesses/opencode/generate.py"),
                            "--output", str(out)], check=True)
            for name in ("local", "opencode-openai-deepseek"):
                folder = out / "profiles" / name
                config = json.loads((folder / "t3.json").read_text())
                control = json.loads((folder / "control-plane.json").read_text())
                fragment = json.loads((folder / "agent-routing.json").read_text())
                roles = fragment["agent"]
                self.assertEqual(config, render({**control["primary"], **fragment,
                                                 "agent": {**roles, **control["builtins"]}}))
                self.assertEqual(len(config["agents"]), 11)
                if name != "local":
                    self.assertNotIn("providers", config)
                    continue
                provider = config["providers"]["omlx"]
                self.assertEqual(provider["settings"], {
                    "baseURL": "http://127.0.0.1:8000/v1",
                    "apiKey": "{file:~/.local/state/agent-orchestration/omlx-key}",
                })
                model = config["model"].removeprefix("omlx/")
                self.assertEqual(provider["models"][model]["variants"],
                                 [{"id": "low", "body": {"reasoning_effort": "low"}}])

    def test_delegation_is_scoped_to_hybrid_and_preserves_provider_prompts(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "opencode"
            subprocess.run([sys.executable, str(ROOT / "harnesses/opencode/generate.py"),
                            "--output", str(out)], check=True)
            hybrid = out / "profiles" / "opencode-openai-deepseek"
            local = out / "profiles" / "local"
            config = json.loads((hybrid / "t3.json").read_text())
            self.assertEqual(config["instructions"],
                             ["~/.config/opencode/profiles/opencode-openai-deepseek/delegation.md"])
            policy = (hybrid / "delegation.md").read_text()
            self.assertEqual(policy, (PROFILES / "opencode-openai-deepseek.md").read_text())
            for rule in ("at most 6", "at most 1", "both DeepSeek attempts", "one Astra repair",
                         "current diff", "one sentence", "stop and ask the user"):
                self.assertIn(rule, policy)
            self.assertEqual({name for name, agent in config["agents"].items()
                              if "description" in agent}, {"worker", "worker-complex"})
            for agent in config["agents"].values():
                self.assertNotIn("system", agent)
            self.assertFalse((local / "delegation.md").exists())
            local_config = json.loads((local / "t3.json").read_text())
            self.assertNotIn("instructions", local_config)
            self.assertTrue(all(set(a) == {"model"} for a in local_config["agents"].values()))
            self.assertNotIn("DeepSeek attempts", (out / "AGENTS.md").read_text())

    def test_multiple_variants_are_sorted_and_unique(self):
        from harnesses.opencode.t3_config import render

        config = render({"model": "omlx/example", "variant": "low", "agent": {
            "worker": {"model": "omlx/example", "variant": "low"},
            "planner": {"model": "omlx/example", "variant": "high"},
        }})
        variants = config["providers"]["omlx"]["models"]["example"]["variants"]
        self.assertEqual([v["id"] for v in variants], ["high", "low"])


if __name__ == "__main__":
    unittest.main()
