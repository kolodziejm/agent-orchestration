"""Contracts for opt-in local inference through oMLX."""
import json
import tempfile
import unittest
from pathlib import Path

import yaml

from harnesses import route_presets
from harnesses.omp import generate as omp
from harnesses.omp import install

MODEL = "omlx/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp"


class MistralLocalTests(unittest.TestCase):
    def test_isolated_omp_bundle(self):
        self.assertIn("mistral-local", install.PROFILES)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "bundle"
            omp.generate(out, "mistral-local")
            roles = yaml.safe_load((out / "config.yml").read_text())["modelRoles"]
            self.assertEqual(roles["smol"], MODEL)
            for role, value in roles.items():
                if role != "smol":
                    self.assertEqual(value, MODEL + ":low", role)
            self.assertEqual(json.loads((out / "manifest.json").read_text())["source"], "pi-mistral-local.toml")
            self.assertNotIn("api_key", (out / "config.yml").read_text())

    def test_only_three_roles_switch_in_delegation_presets(self):
        presets = route_presets.build_presets()
        self.assertEqual(set(presets), {"deepseek-go", "local"})
        for name, model in (("local", MODEL), ("deepseek-go", "opencode-go/deepseek-v4.1-flash")):
            entry = presets[name]
            self.assertEqual(entry["providerInstanceId"], "local" if name == "local" else "opencode")
            self.assertEqual(set(entry["roles"]), {"explorer", "validator", "worker"})
            for selection in entry["roles"].values():
                self.assertEqual(selection["model"], model)

    def test_other_omp_profiles_keep_their_provider_allowlists(self):
        for name, (_, _, providers) in omp.PROFILES.items():
            if name != "mistral-local":
                with self.assertRaises(SystemExit):
                    omp.model_selector(MODEL, providers)
