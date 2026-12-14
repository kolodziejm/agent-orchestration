#!/usr/bin/env python3
"""Generate Codex subagent definitions from the routing policy and active profile."""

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

ROOT = Path(__file__).resolve().parents[2]
# Unresolved on purpose: resolving here would make the argparse default
# already-resolved, so a symlink swapped in at "build/codex" would
# never hit the is_symlink() check below when --output is omitted.
DEFAULT_OUTPUT = ROOT / "build" / "codex"
DEFAULT_PROFILE = "codex"
TEMP_ROOT = Path(tempfile.gettempdir()).resolve()

CODEX_MODEL_PREFIX = "openai/"
CODEX_REASONING_EFFORTS = {"max": "xhigh"}


def load_toml(path: Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def load_profile(name: str) -> dict:
    path = ROOT / "profiles" / f"{name}.toml"
    if not path.is_file():
        raise SystemExit(f"Missing profile: {path}")

    profile = load_toml(path)
    if profile.get("name") != name:
        raise SystemExit(f"Profile name mismatch in {path}")
    harness = profile.get("harness", "opencode")
    if harness not in {"opencode", "codex"}:
        raise SystemExit(
            f"Profile {name!r} declares harness = {harness!r}; Codex will not generate it"
        )

    return profile


def codex_model(model: str) -> str:
    if not model.startswith(CODEX_MODEL_PREFIX):
        raise SystemExit(f"Codex profile models must use {CODEX_MODEL_PREFIX!r}: {model!r}")

    return model.removeprefix(CODEX_MODEL_PREFIX)


def reasoning_effort(model_config: dict) -> str:
    variant = model_config.get("variant")
    if not isinstance(variant, str) or not variant:
        raise SystemExit(f"Missing profile reasoning variant: {model_config!r}")

    return CODEX_REASONING_EFFORTS.get(variant, variant)


def sandbox_mode(role_config: dict) -> str:
    if role_config.get("edit") == "deny":
        return "read-only"
    if role_config.get("edit") == "allow":
        return "workspace-write"

    raise SystemExit(
        "Codex does not support routing edit permission: "
        f"{role_config.get('edit')!r}"
    )


def toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def generate_agent(role: str, role_config: dict, model_config: dict) -> str:
    # Use one canonical description for selection and Codex's required instructions.
    description = toml_string(role_config["description"])
    return "\n".join(
        [
            f"name = {toml_string(role)}",
            f"description = {description}",
            f"developer_instructions = {description}",
            f"model = {toml_string(codex_model(model_config['model']))}",
            f"model_reasoning_effort = {toml_string(reasoning_effort(model_config))}",
            f"sandbox_mode = {toml_string(sandbox_mode(role_config))}",
            "",
        ]
    )


def generate_control_plane(profile: dict) -> str:
    """Generate profile control intent using Codex model and effort names."""
    control_plane = profile["control_plane"]
    lines = [f"small_model = {toml_string(codex_model(control_plane['small_model']))}", ""]
    for section, config in (
        ("primary", control_plane["primary"]),
        ("builtins.build", control_plane["builtins"]["build"]),
        ("builtins.plan", control_plane["builtins"]["plan"]),
    ):
        lines.extend(
            [
                f"[{section}]",
                f"model = {toml_string(codex_model(config['model']))}",
                f"effort = {toml_string(config['effort'])}",
                "",
            ]
        )
    return "\n".join(lines)


def validate_inputs(profile_name: str) -> None:
    routing = load_toml(ROOT / "policy" / "routing.toml")
    roles = routing["roles"]
    profile = load_profile(profile_name)
    validate_profile(
        profile,
        ROOT / "profiles" / f"{profile_name}.toml",
        set(roles),
        "codex",
        require_role_variants=True,
    )
    models = profile.get("models", {})

    if set(models) != set(roles):
        missing = sorted(set(roles) - set(models))
        extra = sorted(set(models) - set(roles))
        raise SystemExit(f"Profile {profile_name} mismatch: missing={missing}, extra={extra}")

    for role, role_config in roles.items():
        validate_capabilities(role, role_config, "codex")
        generate_agent(role, role_config, models[role])


def generate_into(output: Path, profile_name: str = DEFAULT_PROFILE) -> None:
    routing = load_toml(ROOT / "policy" / "routing.toml")
    roles = routing["roles"]
    profile = load_profile(profile_name)
    models = profile["models"]

    for role, role_config in roles.items():
        validate_capabilities(role, role_config, "codex")

    (output / "agents").mkdir(parents=True, exist_ok=True)
    (output / "control-plane.toml").write_text(generate_control_plane(profile))
    (output / "AGENTS.md").write_text(managed_instruction_section())
    for role, role_config in roles.items():
        (output / "agents" / f"{role}.toml").write_text(
            generate_agent(role, role_config, models[role])
        )
    # Codex has no installer and no bundle manifest: the operator copies `skills/` by hand,
    # supporting files included.
    write_skills(output)


def assert_safe_output(output: Path) -> Path:
    return shared_assert_safe_output(output, DEFAULT_OUTPUT, TEMP_ROOT)


def generate(output: Path, profile_name: str = DEFAULT_PROFILE) -> None:
    output = assert_safe_output(output)
    validate_inputs(profile_name)
    output.parent.mkdir(parents=True, exist_ok=True)
    staging_root = Path(tempfile.mkdtemp(prefix=f".{output.name}.generate-", dir=output.parent))
    staged = staging_root / "result"
    old = output.parent / f".{output.name}.old-{uuid.uuid4().hex}"
    allowed_root = ROOT if output == DEFAULT_OUTPUT.resolve() else TEMP_ROOT
    try:
        generate_into(staged, profile_name)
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
            if old.is_dir():
                shutil.rmtree(old)
            else:
                old.unlink()
    finally:
        if staging_root.exists():
            assert_safe_rename(staging_root, allowed_root)
            shutil.rmtree(staging_root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--profile", default=DEFAULT_PROFILE)
    args = parser.parse_args()
    generate(args.output, args.profile)
