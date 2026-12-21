#!/usr/bin/env python3
"""Generate an Antigravity plugin bundle from the routing policy.

Antigravity permission and model-routing notes:

- `bash = "ask"` in policy/routing.toml has no per-subagent prompt override in
  Antigravity agent frontmatter; shell approval is enforced by Antigravity's
  sandbox and user policy. Roles with `bash = "ask"` therefore receive
  `run_command` and `manage_task` so they can run read-only checks and tests.
  Structurally read-only roles with `bash = "deny"` (`planner`,
  `design-partner`, and `ux-critic`) omit `run_command` and `manage_task`.
- Antigravity plugins carry `plugin.json`, `agents/<role>.md`,
  `rules/AGENTS.md` (the managed orchestration policy section), `skills/`, and
  `_shared/control-plane.md` (recorded primary-model intent).
- Antigravity subagents route to model tiers (`inherit`, `flash_lite`, `flash`,
  `pro`) via the `model` frontmatter field; per-role reasoning effort is not a
  separate frontmatter key in Antigravity and stays recorded in the profile.
"""

from __future__ import annotations

import sys

if sys.version_info < (3, 11):
    raise SystemExit("Python 3.11 or newer is required (tomllib).")

import argparse
import json
import re
import shutil
import tempfile
import tomllib
import uuid
from pathlib import Path

HARNESSES_DIR = Path(__file__).resolve().parents[1]
if str(HARNESSES_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESSES_DIR))

from common import assert_safe_output as shared_assert_safe_output
from common import assert_safe_rename, managed_instruction_section
from common import validate_capabilities, validate_profile, write_skills

ROOT = Path(__file__).resolve().parents[2]
# Unresolved on purpose: resolving here would make the argparse default
# already-resolved, so a symlink swapped in at "build/antigravity" would
# never hit the is_symlink() check below when --output is omitted.
DEFAULT_OUTPUT = ROOT / "build" / "antigravity"
TEMP_ROOT = Path(tempfile.gettempdir()).resolve()

PLUGIN_METADATA = {
    "name": "agent-orchestration",
    "displayName": "Agent Orchestration",
    "version": "1.0.0",
    "description": "Orchestration policy, subagent roles, and workflows generated from agent-orchestration.",
}
VALID_HARNESSES = {"opencode", "codex", "claude-code", "pi", "dsh", "antigravity"}
VALID_SUBAGENT_MODELS = frozenset({"inherit", "flash_lite", "flash", "pro"})
SAFE_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def load_toml(path: Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def load_antigravity_profile() -> dict:
    candidates = []
    for path in sorted((ROOT / "profiles" / "archive").glob("*.toml")):
        profile = load_toml(path)
        harness = profile.get("harness", "opencode")
        if harness not in VALID_HARNESSES:
            raise SystemExit(f"Invalid harness in {path}: {harness!r}")
        if harness == "antigravity":
            candidates.append(profile)
    if len(candidates) != 1:
        raise SystemExit(
            'Expected exactly one profile with harness = "antigravity" under '
            f"profiles/, found {len(candidates)}"
        )
    return candidates[0]


def tools_for(config: dict, native_vision: bool, role: str | None = None) -> list[str]:
    del native_vision, role
    tools = ["read_file", "search_web"]
    bash = config.get("bash", "allow")
    if bash in {"allow", "ask"}:
        tools.extend(["run_command", "manage_task"])
    elif bash != "deny":
        raise SystemExit(f"Antigravity does not support routing bash permission: {bash!r}")
    edit = config["edit"]
    if edit == "allow":
        tools.extend(["edit_file", "write_file"])
    elif edit != "deny":
        raise SystemExit(f"Antigravity does not support routing edit permission: {edit!r}")
    return tools


def require_subagent_mode(role: str, config: dict) -> None:
    mode = config.get("mode")
    if mode != "subagent":
        raise SystemExit(
            f"Antigravity harness only generates subagent roles: {role!r} has mode {mode!r}"
        )


def scalar_token(value: str, label: str) -> str:
    if not SAFE_TOKEN.fullmatch(value):
        raise SystemExit(f"Unsafe frontmatter {label} token: {value!r}")
    return value


def frontmatter(role: str, config: dict, model_config: dict, native_vision: bool) -> str:
    model = scalar_token(model_config["model"], "model")
    if model not in VALID_SUBAGENT_MODELS:
        raise SystemExit(
            f"Unsupported Antigravity subagent model for {role}: {model!r}; "
            f"supported values are {sorted(VALID_SUBAGENT_MODELS)}"
        )
    tools = [scalar_token(token, "tools") for token in tools_for(config, native_vision, role)]
    lines = [
        "---",
        f"name: {json.dumps(role)}",
        f"description: {json.dumps(config['description'])}",
        "subagent: true",
        "mainAgent: false",
        f"model: {model}",
        f"tools: {json.dumps(tools)}",
        "---",
        "",
    ]
    return "\n".join(lines)


def generate_control_plane(profile: dict) -> str:
    """Explain the selected intent without claiming Antigravity installed it."""
    control_plane = profile["control_plane"]
    primary = control_plane["primary"]
    build = control_plane["builtins"]["build"]
    plan = control_plane["builtins"]["plan"]
    return "\n".join(
        [
            "# Antigravity control-plane intent",
            "",
            "Antigravity plugins cannot install the primary control plane. The primary model,",
            "small model, and built-in build/plan selections require manual app or T3 Code",
            "configuration. This file records the selected profile intent; it is not an",
            "installed runtime configuration.",
            "",
            f"- primary: {primary['model']} ({primary['effort']})",
            f"- small_model: {control_plane['small_model']}",
            f"- build: {build['model']} ({build['effort']})",
            f"- plan: {plan['model']} ({plan['effort']})",
            "",
        ]
    )


def assert_safe_output(output: Path) -> Path:
    return shared_assert_safe_output(output, DEFAULT_OUTPUT, TEMP_ROOT)


def generate_into(output: Path) -> None:
    routing = load_toml(ROOT / "policy" / "routing.toml")
    roles = routing["roles"]

    profile = load_antigravity_profile()
    models = profile["models"]
    expected_roles = set(roles)
    validate_profile(
        profile,
        ROOT / "profiles" / "archive" / f"{profile['name']}.toml",
        expected_roles,
        "antigravity",
        require_role_variants=True,
    )
    native_vision = bool(profile.get("capabilities", {}).get("native_vision", False))

    for role, config in roles.items():
        validate_capabilities(role, config, "antigravity")

    (output / "agents").mkdir(parents=True)
    (output / "rules").mkdir(parents=True)
    (output / "_shared").mkdir(parents=True)
    (output / "plugin.json").write_text(json.dumps(PLUGIN_METADATA, indent=2) + "\n")
    (output / "_shared" / "control-plane.md").write_text(generate_control_plane(profile))
    (output / "rules" / "AGENTS.md").write_text(managed_instruction_section())

    for role, config in roles.items():
        require_subagent_mode(role, config)
        (output / "agents" / f"{role}.md").write_text(
            frontmatter(role, config, models[role], native_vision)
        )

    skills, skill_files = write_skills(output)

    (output / "manifest.json").write_text(
        json.dumps(
            {
                "format_version": 1,
                "roles": sorted(roles),
                "skills": skills,
                "skill_files": skill_files,
                "profiles": [profile["name"]],
                "control_plane": False,
            },
            indent=2,
        )
        + "\n"
    )


def generate(output: Path) -> None:
    output = assert_safe_output(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    staging_root = Path(tempfile.mkdtemp(prefix=f".{output.name}.generate-", dir=output.parent))
    staged = staging_root / "result"
    old = output.parent / f".{output.name}.old-{uuid.uuid4().hex}"
    allowed_root = ROOT if output == DEFAULT_OUTPUT.resolve() else TEMP_ROOT
    try:
        generate_into(staged)
        had_old = output.exists()
        if had_old:
            assert_safe_rename(output, allowed_root)
            assert_safe_rename(old, allowed_root)
            output.rename(old)
        try:
            assert_safe_rename(staged, allowed_root)
            assert_safe_rename(output, allowed_root)
            staged.rename(output)
        except BaseException:
            if had_old and old.exists() and not output.exists():
                assert_safe_rename(old, allowed_root)
                assert_safe_rename(output, allowed_root)
                old.rename(output)
            raise
        if old.exists():
            assert_safe_rename(old, allowed_root)
            shutil.rmtree(old)
    finally:
        if staging_root.exists():
            assert_safe_rename(staging_root, allowed_root)
            shutil.rmtree(staging_root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    generate(args.output)
