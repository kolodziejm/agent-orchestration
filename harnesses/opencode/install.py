#!/usr/bin/env python3
"""Install generated OpenCode policy artifacts with diff, backup, rollback, and validation."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HARNESSES_DIR = Path(__file__).resolve().parents[1]
if str(HARNESSES_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESSES_DIR))

from common import claimed_skill_files, read_bundle_skill_file, read_text_exact
from common import remove_empty_skill_directories, skill_file_path, upsert_managed_section
from common import validate_skill_files
from opencode.t3_config import HYBRID_PROFILE, HYBRID_RULES

ROOT = Path(__file__).resolve().parents[2]
GENERATE = ROOT / "harnesses" / "opencode" / "generate.py"
MANIFEST_NAME = ".agent-orchestration.manifest.json"
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
# User-owned and shared: only its managed section is ever written, so it is never
# a manifest claim, an adoption collision, or a deletion.
INSTRUCTION_FILE = "AGENTS.md"
# These are installer-owned subprocess boundaries. Keep them finite and fixed;
# callers cannot turn a stalled generator or runtime diagnostic into an
# unbounded install.
GENERATE_TIMEOUT_SECONDS = 120
OPENCODE_CONFIG_TIMEOUT_SECONDS = 30


class InstallTimeoutError(RuntimeError):
    """A bounded installer subprocess exceeded its owned deadline."""


def _run_checked_with_timeout(
    command: list[str], *, timeout: int, operation: str, recovery: str, **run_kwargs: object
) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(command, check=True, timeout=timeout, **run_kwargs)
    except subprocess.TimeoutExpired as error:
        raise InstallTimeoutError(
            f"{operation} timed out after {timeout}s; {recovery}"
        ) from error


def text_diff(current: Path, desired: str | bytes, label: str) -> str:
    if isinstance(desired, bytes):
        desired = desired.decode("utf-8", errors="replace")
    before = current.read_text().splitlines(keepends=True) if current.exists() else []
    after = desired.splitlines(keepends=True)
    return "".join(difflib.unified_diff(before, after, fromfile=str(current), tofile=label))


def legacy_instruction_paths(target: Path, profiles: set[str]) -> set[str]:
    """Frozen cleanup set: instruction files an earlier installer registered.

    The shared policy lives in the managed section of `AGENTS.md`. The two
    legacy paths stay listed only so an existing installation is cleaned: they
    are filtered out of every surviving `instructions` array and unlinked when
    present on disk.
    """
    paths = {str(target / "profiles" / "_shared" / "orchestration-core.md")}
    paths.update(str(target / "profiles" / name / "orchestration.md") for name in profiles)
    return paths


def control_plane_field_labels(config_path: Path) -> tuple[str, ...]:
    return (
        f"{config_path} (model)",
        f"{config_path} (variant)",
        f"{config_path} (small_model)",
        f"{config_path} (agent.build)",
        f"{config_path} (agent.plan)",
    )


def validate_manifest(manifest: dict, label: str) -> None:
    if manifest.get("format_version") != 1:
        raise SystemExit(f"Unsupported {label} format_version")
    for key in ("roles", "profiles"):
        values = manifest.get(key)
        if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
            raise SystemExit(f"Invalid {label} {key}")
        if len(values) != len(set(values)):
            raise SystemExit(f"Duplicate names in {label} {key}")
        for value in values:
            if not SAFE_NAME.fullmatch(value) or value in {".", ".."}:
                raise SystemExit(f"Unsafe name in {label} {key}: {value!r}")
    control_plane = manifest.get("control_plane", False)
    if not isinstance(control_plane, bool):
        raise SystemExit(f"Invalid {label} control_plane")
    # Optional name lists: a manifest written before a key existed claims nothing for it.
    for key in ("workflows", "skills"):
        values = manifest.get(key, [])
        if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
            raise SystemExit(f"Invalid {label} {key}")
        if len(values) != len(set(values)):
            raise SystemExit(f"Duplicate names in {label} {key}")
        for value in values:
            if not SAFE_NAME.fullmatch(value) or value in {".", ".."}:
                raise SystemExit(f"Unsafe name in {label} {key}: {value!r}")
    validate_skill_files(manifest, label)


def _has_entry(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def _matches(path: Path, content: str | bytes) -> bool:
    """Compare an installed file with its desired content; skills are exact bytes."""
    if not path.exists():
        return False
    if isinstance(content, bytes):
        return path.read_bytes() == content
    return path.read_text() == content


def unmanaged_collisions(
    current_manifest: dict, target: Path, generated: Path | None = None
) -> list[str]:
    """Find managed names already present before this adapter was adopted."""
    collisions: list[str] = []
    roles = set(current_manifest["roles"])
    profiles = set(current_manifest["profiles"])
    workflows = set(current_manifest.get("workflows", []))

    for workflow in sorted(workflows):
        path = target / "workflows" / f"{workflow}.md"
        if _has_entry(path):
            collisions.append(str(path))

    for role in sorted(roles):
        path = target / "agents" / f"{role}.md"
        if _has_entry(path):
            collisions.append(str(path))

    for relative in sorted(claimed_skill_files(current_manifest)):
        path = skill_file_path(target, relative)
        if _has_entry(path):
            collisions.append(str(path))

    shared = target / "profiles" / "_shared" / "orchestration-core.md"
    if _has_entry(shared):
        collisions.append(str(shared))

    for name in sorted(profiles):
        profile = target / "profiles" / name
        addendum = profile / "orchestration.md"
        if _has_entry(addendum):
            collisions.append(str(addendum))

        config_path = profile / "opencode.json"
        if not _has_entry(config_path):
            continue
        config = json.loads(config_path.read_text())
        agents = config.get("agent", {})
        if isinstance(agents, dict):
            collisions.extend(
                f"{config_path} (agent.{role})"
                for role in sorted(roles)
                if role in agents
            )
            if generated is not None and current_manifest.get("control_plane", False):
                labels = control_plane_field_labels(config_path)
                control = json.loads(
                    (generated / "profiles" / name / "control-plane.json").read_text()
                )
                if any(key in config for key in ("model", "variant", "small_model")):
                    labels = control_plane_field_labels(config_path)
                    collisions.extend(
                        label
                        for label, key in zip(labels[:3], ("model", "variant", "small_model"))
                        if key in config
                    )
                collisions.extend(
                    label
                    for label, key in zip(
                        labels[3:], ("build", "plan")
                    )
                    if key in agents
                )

    return collisions


def load_and_preflight_manifests(
    generated: Path, target: Path, adopt: bool = False
) -> tuple[dict, dict]:
    current_manifest = json.loads((generated / "manifest.json").read_text())
    validate_manifest(current_manifest, "generated manifest")

    manifest_path = target / MANIFEST_NAME
    assert_safe_destination(manifest_path, target)
    manifest_exists = _has_entry(manifest_path)
    previous_manifest = (
        json.loads(manifest_path.read_text())
        if manifest_exists
        else {"format_version": 1, "roles": [], "profiles": []}
    )
    validate_manifest(previous_manifest, "installed manifest")

    roles = set(current_manifest["roles"]) | set(previous_manifest["roles"])
    profiles = set(current_manifest["profiles"]) | set(previous_manifest["profiles"])
    paths = {
        target / MANIFEST_NAME,
        target / INSTRUCTION_FILE,
    }
    paths.update(target / "agents" / f"{role}.md" for role in roles)
    paths.update(target / "workflows" / f"{workflow}.md" for workflow in current_manifest.get("workflows", []))
    paths.update(target / "workflows" / f"{workflow}.md" for workflow in previous_manifest.get("workflows", []))
    paths.update(
        skill_file_path(target, relative)
        for manifest in (current_manifest, previous_manifest)
        for relative in claimed_skill_files(manifest)
    )
    for name in profiles:
        paths.add(target / "profiles" / name / "opencode.json")
        paths.add(target / "profiles" / name / "orchestration.md")
        if name == HYBRID_PROFILE:
            paths.add(target / "profiles" / name / "delegation.md")
    paths.add(target / "profiles" / "_shared" / "orchestration-core.md")
    for path in paths:
        assert_safe_destination(path, target)

    if not manifest_exists and not adopt:
        collisions = unmanaged_collisions(current_manifest, target, generated)
        if collisions:
            details = "\n".join(f"  - {path}" for path in collisions)
            raise SystemExit(
                "OpenCode adoption required: existing unmanaged managed names found:\n"
                f"{details}\nRun again with --adopt to take ownership."
            )
    return current_manifest, previous_manifest


def desired_state(
    generated: Path, target: Path, adopt: bool = False
) -> tuple[dict[Path, str | bytes], set[Path]]:
    files: dict[Path, str | bytes] = {}
    deletions: set[Path] = set()

    current_manifest, previous_manifest = load_and_preflight_manifests(generated, target, adopt)
    manifest_path = target / MANIFEST_NAME
    current_roles = set(current_manifest["roles"])
    previous_roles = set(previous_manifest.get("roles", []))
    current_profiles = set(current_manifest["profiles"])
    previous_profiles = set(previous_manifest.get("profiles", []))
    current_workflows = set(current_manifest.get("workflows", []))
    previous_workflows = set(previous_manifest.get("workflows", []))
    stale_roles = previous_roles - current_roles
    stale_workflows = previous_workflows - current_workflows
    current_skill_files = set(claimed_skill_files(current_manifest))
    stale_skill_files = set(claimed_skill_files(previous_manifest)) - current_skill_files
    legacy_instructions = legacy_instruction_paths(target, current_profiles | previous_profiles)
    previous_control_plane = bool(previous_manifest.get("control_plane", False))

    for role in current_roles:
        source = generated / "agents" / f"{role}.md"
        files[target / "agents" / source.name] = source.read_text()
    for role in stale_roles:
        deletions.add(target / "agents" / f"{role}.md")

    for workflow in current_workflows:
        source = generated / "workflows" / f"{workflow}.md"
        files[target / "workflows" / source.name] = source.read_text()
    for workflow in stale_workflows:
        deletions.add(target / "workflows" / f"{workflow}.md")

    # Skill files are copied as bytes so each installed file is the repository file
    # exactly. Only the claimed paths (each skill's SKILL.md and supporting files) are
    # planned; any other skill or file in the same directories is operator-owned and
    # never appears in a write or a deletion.
    for relative in sorted(current_skill_files):
        files[skill_file_path(target, relative)] = read_bundle_skill_file(generated, relative)
    for relative in stale_skill_files:
        deletions.add(skill_file_path(target, relative))

    for legacy in legacy_instructions:
        deletions.add(Path(legacy))

    # Read without newline translation and plan a write only for a real change, so
    # user bytes outside the managed section round-trip and a repeat install is a no-op.
    agents_md_path = target / INSTRUCTION_FILE
    existing_agents_md = read_text_exact(agents_md_path) if agents_md_path.exists() else None
    merged_agents_md = upsert_managed_section(
        existing_agents_md, (generated / INSTRUCTION_FILE).read_text(), str(agents_md_path)
    )
    if merged_agents_md != existing_agents_md:
        files[agents_md_path] = merged_agents_md

    for name in sorted(current_profiles | previous_profiles):
        profile_dir = generated / "profiles" / name
        config_path = target / "profiles" / name / "opencode.json"
        if name not in current_profiles:
            deletions.add(target / "profiles" / name / "orchestration.md")
        if not config_path.exists():
            if name in previous_profiles and name in current_profiles:
                raise SystemExit(f"Missing target profile config: {config_path}")
            continue

        config = json.loads(config_path.read_text())
        agents = config.setdefault("agent", {})
        if not isinstance(agents, dict):
            raise SystemExit(f"Invalid OpenCode agent configuration: {config_path}")
        roles_to_remove = stale_roles if name in current_profiles else previous_roles
        for role in roles_to_remove:
            agents.pop(role, None)

        existing_instructions = config.get("instructions", [])
        unrelated_instructions = [
            value for value in existing_instructions if value not in legacy_instructions
        ]

        if name == HYBRID_PROFILE:
            policy_path = config_path.with_name("delegation.md")
            managed = {str(policy_path), f"~/.config/opencode/{HYBRID_RULES}"}
            registered = bool(managed.intersection(existing_instructions))
            unrelated_instructions = [p for p in unrelated_instructions if p not in managed]
            if name in current_profiles:
                policy = (profile_dir / "delegation.md").read_text()
                if _has_entry(policy_path) and not registered and not adopt and not _matches(policy_path, policy):
                    raise SystemExit(f"Unmanaged profile instructions: {policy_path}. Review before --adopt.")
                files[policy_path] = policy
                unrelated_instructions.append(str(policy_path))
            elif registered:
                deletions.add(policy_path)

        if name in current_profiles:
            fragment = json.loads((profile_dir / "agent-routing.json").read_text())
            agents.update(fragment["agent"])
            control = json.loads((profile_dir / "control-plane.json").read_text())
            config["model"] = control["primary"]["model"]
            config["variant"] = control["primary"]["variant"]
            config["small_model"] = control["small_model"]
            agents.update(control["builtins"])
            config["instructions"] = unrelated_instructions
        else:
            config["instructions"] = unrelated_instructions
            if previous_control_plane:
                config.pop("model", None)
                config.pop("variant", None)
                config.pop("small_model", None)
                agents.pop("build", None)
                agents.pop("plan", None)

        files[config_path] = json.dumps(config, indent=2) + "\n"

    installed_manifest = dict(current_manifest)
    installed_manifest["profiles"] = sorted(
        name for name in current_profiles if (target / "profiles" / name / "opencode.json").exists()
    )
    files[manifest_path] = json.dumps(installed_manifest, indent=2) + "\n"
    return files, deletions - set(files)


def assert_safe_destination(path: Path, target: Path) -> None:
    resolved_target = target.resolve()
    try:
        path.resolve(strict=False).relative_to(resolved_target)
    except ValueError as error:
        raise SystemExit(f"Refusing path outside target: {path}") from error
    if path.is_symlink():
        raise SystemExit(f"Refusing to replace symlink: {path}")
    current = path.parent
    while current != target:
        if current.is_symlink():
            raise SystemExit(f"Refusing path below symlinked directory: {current}")
        if current == current.parent:
            raise SystemExit(f"Refusing path outside target: {path}")
        current = current.parent


def install(target: Path, dry_run: bool, validate: bool, adopt: bool = False) -> int:
    target = target.expanduser()
    if target.is_symlink():
        raise SystemExit(f"Refusing symlinked target root: {target}")
    target = target.resolve()
    with tempfile.TemporaryDirectory(prefix="agent-orchestration-") as directory:
        generated = Path(directory) / "opencode"
        _run_checked_with_timeout(
            [sys.executable, str(GENERATE), "--output", str(generated)],
            timeout=GENERATE_TIMEOUT_SECONDS,
            operation="OpenCode generator",
            recovery="no target files were changed; check generator dependencies and retry.",
        )
        files, deletions = desired_state(generated, target, adopt)
        changed = {
            path: content for path, content in files.items() if not _matches(path, content)
        }
        deleted = {path for path in deletions if path.exists()}

        if not changed and not deleted:
            print("OpenCode configuration is already synchronized.")
            return 0

        for path, content in changed.items():
            print(text_diff(path, content, f"generated:{path.relative_to(target)}"), end="")
        for path in sorted(deleted):
            print(text_diff(path, "", f"deleted:{path.relative_to(target)}"), end="")

        if dry_run:
            print(f"DRY RUN: {len(changed)} write(s), {len(deleted)} deletion(s).")
            return 0

        affected = set(changed) | deleted
        for path in affected:
            assert_safe_destination(path, target)

        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_base = Path.home() / ".local" / "state" / "agent-orchestration" / "backups"
        backup_base.mkdir(parents=True, exist_ok=True)
        backup_root = Path(tempfile.mkdtemp(prefix=f"{stamp}-", dir=backup_base)) / "opencode"
        originals: dict[Path, bytes | None] = {
            path: path.read_bytes() if path.exists() else None for path in affected
        }

        # Complete every backup before the first mutation.
        for path, original in originals.items():
            if original is None:
                continue
            backup = backup_root / path.relative_to(target)
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(original)

        try:
            for path, content in changed.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                if isinstance(content, bytes):
                    path.write_bytes(content)
                else:
                    path.write_text(content)
            for path in deleted:
                path.unlink()

            if validate:
                installed_manifest = json.loads(files[target / MANIFEST_NAME])
                for name in installed_manifest["profiles"]:
                    config = target / "profiles" / name / "opencode.json"
                    env = os.environ.copy()
                    env["OPENCODE_CONFIG"] = str(config)
                    _run_checked_with_timeout(
                        ["opencode", "debug", "config"],
                        timeout=OPENCODE_CONFIG_TIMEOUT_SECONDS,
                        operation=f"opencode debug config for {config}",
                        recovery=(
                            "all changed files were rolled back; check the OpenCode runtime "
                            "and profile config before retrying."
                        ),
                        cwd=Path.home(),
                        env=env,
                        stdout=subprocess.DEVNULL,
                    )
        except BaseException:
            for path, original in originals.items():
                if original is None:
                    path.unlink(missing_ok=True)
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(original)
            print("Installation failed; all changed files were rolled back.", file=sys.stderr)
            raise

        remove_empty_skill_directories(deleted, target)
        print(f"Installed {len(changed)} write(s), {len(deleted)} deletion(s). Backup: {backup_root}")
        return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, default=Path.home() / ".config" / "opencode")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-validate", action="store_true")
    parser.add_argument(
        "--adopt",
        action="store_true",
        help="take ownership of existing managed names on first installation",
    )
    args = parser.parse_args()
    try:
        raise SystemExit(install(args.target, args.dry_run, not args.skip_validate, args.adopt))
    except InstallTimeoutError as error:
        print(f"OpenCode installation error: {error}", file=sys.stderr)
        raise SystemExit(1) from error
