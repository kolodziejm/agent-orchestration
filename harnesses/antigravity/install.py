#!/usr/bin/env python3
"""Install the generated Antigravity plugin bundle with diff, backup, and rollback."""

from __future__ import annotations

import argparse
import difflib
import json
import re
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

ROOT = Path(__file__).resolve().parents[2]
GENERATE = ROOT / "harnesses" / "antigravity" / "generate.py"
DEFAULT_TARGET = Path.home() / ".gemini" / "config" / "plugins" / "agent-orchestration"
MANIFEST_NAME = ".agent-orchestration.manifest.json"
PLUGIN_JSON = "plugin.json"
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
CONTROL_PLANE_NOTE = Path("_shared") / "control-plane.md"
# Operator-owned and shared: only its managed section is ever written, so it is
# never a manifest claim, an adoption collision, or a deletion.
INSTRUCTION_FILE = Path("rules") / "AGENTS.md"


def text_diff(current: Path, desired: str | bytes, label: str) -> str:
    if isinstance(desired, bytes):
        desired = desired.decode("utf-8", errors="replace")
    before = current.read_text().splitlines(keepends=True) if current.exists() else []
    after = desired.splitlines(keepends=True)
    return "".join(difflib.unified_diff(before, after, fromfile=str(current), tofile=label))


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
    for key in ("skills",):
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
    if not path.exists():
        return False
    if isinstance(content, bytes):
        return path.read_bytes() == content
    return path.read_text() == content


def unmanaged_collisions(current_manifest: dict, target: Path) -> list[str]:
    collisions: list[str] = []
    if _has_entry(target / PLUGIN_JSON):
        collisions.append(str(target / PLUGIN_JSON))
    collisions.extend(
        str(target / "agents" / f"{role}.md")
        for role in sorted(current_manifest["roles"])
        if _has_entry(target / "agents" / f"{role}.md")
    )
    collisions.extend(
        str(skill_file_path(target, relative))
        for relative in sorted(claimed_skill_files(current_manifest))
        if _has_entry(skill_file_path(target, relative))
    )
    control_note = target / CONTROL_PLANE_NOTE
    if _has_entry(control_note):
        collisions.append(str(control_note))
    return collisions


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
    paths = {
        target / MANIFEST_NAME,
        target / PLUGIN_JSON,
        target / INSTRUCTION_FILE,
        target / CONTROL_PLANE_NOTE,
    }
    paths.update(target / "agents" / f"{role}.md" for role in roles)
    paths.update(
        skill_file_path(target, relative)
        for manifest in (current_manifest, previous_manifest)
        for relative in claimed_skill_files(manifest)
    )
    for path in paths:
        assert_safe_destination(path, target)

    if not manifest_exists and not adopt:
        collisions = unmanaged_collisions(current_manifest, target)
        if collisions:
            details = "\n".join(f"  - {path}" for path in collisions)
            raise SystemExit(
                "Antigravity adoption required: existing unmanaged managed names found:\n"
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
    stale_roles = previous_roles - current_roles
    current_skill_files = set(claimed_skill_files(current_manifest))
    stale_skill_files = set(claimed_skill_files(previous_manifest)) - current_skill_files

    files[target / PLUGIN_JSON] = (generated / PLUGIN_JSON).read_text()

    for role in current_roles:
        source = generated / "agents" / f"{role}.md"
        files[target / "agents" / source.name] = source.read_text()
    for role in stale_roles:
        deletions.add(target / "agents" / f"{role}.md")

    for relative in sorted(current_skill_files):
        files[skill_file_path(target, relative)] = read_bundle_skill_file(generated, relative)
    for relative in stale_skill_files:
        deletions.add(skill_file_path(target, relative))

    instruction_path = target / INSTRUCTION_FILE
    existing_instruction = (
        read_text_exact(instruction_path) if instruction_path.exists() else None
    )
    merged_instruction = upsert_managed_section(
        existing_instruction,
        (generated / INSTRUCTION_FILE).read_text(),
        str(instruction_path),
    )
    if merged_instruction != existing_instruction:
        files[instruction_path] = merged_instruction

    files[target / CONTROL_PLANE_NOTE] = (generated / CONTROL_PLANE_NOTE).read_text()
    files[manifest_path] = json.dumps(current_manifest, indent=2) + "\n"
    return files, deletions - set(files)


def install(target: Path, dry_run: bool, adopt: bool = False) -> int:
    target = target.expanduser()
    if target.is_symlink():
        raise SystemExit(f"Refusing symlinked target root: {target}")
    target = target.resolve()
    with tempfile.TemporaryDirectory(prefix="agent-orchestration-") as directory:
        generated = Path(directory) / "antigravity"
        subprocess.run([sys.executable, str(GENERATE), "--output", str(generated)], check=True)
        files, deletions = desired_state(generated, target, adopt)
        changed = {
            path: content for path, content in files.items() if not _matches(path, content)
        }
        deleted = {path for path in deletions if path.exists()}

        if not changed and not deleted:
            print("Antigravity plugin configuration is already synchronized.")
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
        backup_root = Path(tempfile.mkdtemp(prefix=f"{stamp}-", dir=backup_base)) / "antigravity"
        originals: dict[Path, bytes | None] = {
            path: path.read_bytes() if path.exists() else None for path in affected
        }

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
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--adopt",
        action="store_true",
        help="take ownership of existing managed names on first installation",
    )
    args = parser.parse_args()
    raise SystemExit(install(args.target, args.dry_run, args.adopt))
