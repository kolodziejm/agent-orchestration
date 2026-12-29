#!/usr/bin/env python3
"""Generate OpenCode harness configuration from the harness-agnostic policy."""

from __future__ import annotations

import sys

if sys.version_info < (3, 11):
    raise SystemExit("Python 3.11 or newer is required (tomllib).")

import argparse
import json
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
from opencode.t3_config import HYBRID_PROFILE, HYBRID_RULES, render as render_t3

ROOT = Path(__file__).resolve().parents[2]
# Unresolved on purpose: resolving here would make the argparse default
# already-resolved, so a symlink swapped in at "build/opencode" would
# never hit the is_symlink() check below when --output is omitted.
DEFAULT_OUTPUT = ROOT / "build" / "opencode"
TEMP_ROOT = Path(tempfile.gettempdir()).resolve()

VALID_HARNESSES = {"opencode", "codex", "claude-code", "pi", "dsh", "antigravity"}


def load_toml(path: Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def frontmatter(role: str, config: dict) -> str:
    lines = [
        "---",
        f"description: {config['description']}",
        f"mode: {config.get('mode', 'subagent')}",
        "permission:",
        f"  edit: {config['edit']}",
        "  bash:",
        f"    \"*\": {config['bash']}",
        "---",
        "",
    ]
    return "\n".join(lines)


def control_plane_fragment(control_plane: dict) -> dict:
    """Translate the profile's harness-neutral control intent to OpenCode keys."""
    return {
        "primary": {
            "model": control_plane["primary"]["model"],
            "variant": control_plane["primary"]["effort"],
        },
        "small_model": control_plane["small_model"],
        "builtins": {
            name: {
                "model": config["model"],
                "variant": config["effort"],
            }
            for name, config in control_plane["builtins"].items()
        },
    }


def assert_safe_output(output: Path) -> Path:
    return shared_assert_safe_output(output, DEFAULT_OUTPUT, TEMP_ROOT)


def generate_into(output: Path) -> None:
    routing = load_toml(ROOT / "policy" / "routing.toml")
    roles = routing["roles"]

    for role, config in roles.items():
        validate_capabilities(role, config, "opencode")

    (output / "agents").mkdir(parents=True)
    (output / "AGENTS.md").write_text(managed_instruction_section())

    for role, config in roles.items():
        (output / "agents" / f"{role}.md").write_text(frontmatter(role, config))

    expected_roles = set(roles)
    profile_names = []
    for profile_path in sorted((ROOT / "profiles").glob("*.toml")):
        profile = load_toml(profile_path)
        harness = profile.get("harness", "opencode")
        if harness not in VALID_HARNESSES:
            raise SystemExit(f"Invalid harness in {profile_path}: {harness!r}")
        if harness != "opencode":
            continue
        name = profile["name"]
        profile_names.append(name)
        models = profile["models"]
        validate_profile(
            profile,
            profile_path,
            expected_roles,
            "opencode",
        )

        destination = output / "profiles" / name
        destination.mkdir(parents=True)
        control = control_plane_fragment(profile["control_plane"])
        agents = {role: dict(value) for role, value in models.items()}
        fragment = {"agent": agents}
        if name == HYBRID_PROFILE:
            # Never change the shared AGENTS.md or the provider's system prompt.
            source = profile_path.with_suffix(".md")
            if profile["addendum"] != source.name or source.is_symlink() or not source.is_file():
                raise SystemExit(f"Expected profile-specific routing instructions: {source}")
            policy = source.read_text()
            if not policy.strip():
                raise SystemExit(f"Empty routing instructions: {source}")
            (destination / "delegation.md").write_text(policy)
            fragment["instructions"] = [f"~/.config/opencode/{HYBRID_RULES}"]
            agents["worker"]["description"] = (
                "Default implementer for features, integrations, tests, refactors, migrations, "
                "bug fixes and specified state machines. Handles each scope's investigation, "
                "implementation and targeted tests in one assignment and reuses the session "
                "for fixes. Up to six independent workers."
            )
            agents["worker-complex"]["description"] = (
                "One at a time. Handles the hard part's investigation, implementation and "
                "targeted tests in one assignment and reuses the session for fixes. Justify "
                "a critical security decision, hard concurrency, a novel difficult algorithm "
                "or the same defect after two worker attempts."
            )
        t3 = render_t3({**control["primary"], **fragment, "agent": {**agents, **control["builtins"]}})
        (destination / "t3.json").write_text(json.dumps(t3, indent=2, sort_keys=True) + "\n")
        (destination / "control-plane.json").write_text(
            json.dumps(control, indent=2, sort_keys=True)
            + "\n"
        )
        (destination / "agent-routing.json").write_text(
            json.dumps(fragment, indent=2, sort_keys=True)
            + "\n"
        )

    if not profile_names:
        # An empty profile set would make the installer delete every managed
        # profile it finds on disk instead of leaving them alone.
        raise SystemExit(
            "No profile with harness = \"opencode\" matched under profiles/; "
            "refusing to generate an empty profile set"
        )

    skills, skill_files = write_skills(output)

    (output / "manifest.json").write_text(
        json.dumps(
            {
                "format_version": 1,
                "roles": sorted(roles),
                "skills": skills,
                "skill_files": skill_files,
                "profiles": sorted(profile_names),
                "control_plane": True,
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
