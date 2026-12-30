#!/usr/bin/env python3
"""Install and launch the pinned pr-review-map release from a shared user cache."""
import argparse
import contextlib
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import time

REVISION = "54a7162032ed7d7e86e3a3a46e981bcc9c17c8ea"
VERSION = "2.2.0"
REPOSITORY = "https://github.com/kolodziejm/pr-review-map.git"


class LauncherError(Exception):
    pass


def release_path():
    base = os.environ.get("XDG_DATA_HOME")
    if base and not Path(base).is_absolute():
        raise LauncherError("XDG_DATA_HOME must be an absolute path.")
    root = Path(base) if base else Path.home() / ".local" / "share"
    return root / "pr-review-map" / "releases" / REVISION


def git(*args, cwd=None):
    try:
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", *map(str, args)],
            cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False,
        )
    except FileNotFoundError as exc:
        raise LauncherError("Git is required to verify or install pr-review-map.") from exc
    if result.returncode:
        raise LauncherError(result.stderr.strip() or "Git command failed.")
    return result.stdout.strip()


def check_pin():
    if not re.fullmatch(r"[0-9a-f]{40}", REVISION) or REVISION == "0" * 40:
        raise LauncherError("This launcher has no pinned release revision.")


def disposable_cache(path):
    parts = Path(path).parts
    return bool(parts) and (
        parts[-1] == ".DS_Store"
        or (len(parts) >= 2 and parts[-2] == "__pycache__" and parts[-1].endswith(".pyc"))
    )


def checkout_is_clean(root):
    # NUL-delimited paths avoid Git's quoting of spaces and non-ASCII names.
    entries = git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored", cwd=root)
    for entry in entries.split("\0"):
        if not entry:
            continue
        if not entry.startswith("!! ") or not disposable_cache(entry[3:]):
            return False
    return True


def verify(root):
    """Check the checkout itself, not just a version marker."""
    check_pin()
    if root.is_symlink() or not root.is_dir():
        raise LauncherError(f"Release directory is missing or is a link: {root}")
    for name in ("VERSION", "bin/pr-review-map"):
        path = root / name
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise LauncherError(f"Release is incomplete: {path}")
    if (root / "VERSION").read_text(encoding="utf-8").strip() != VERSION:
        raise LauncherError(f"Release VERSION does not match {VERSION}: {root}")
    top = git("rev-parse", "--show-toplevel", cwd=root)
    if Path(top).resolve() != root.resolve():
        raise LauncherError(f"Release is not its own Git checkout: {root}")
    if git("rev-parse", "--verify", "HEAD^{commit}", cwd=root) != REVISION:
        raise LauncherError(f"Release revision does not match {REVISION}: {root}")
    git("ls-files", "--error-unmatch", "--", "VERSION", "bin/pr-review-map", cwd=root)
    if not checkout_is_clean(root):
        raise LauncherError(f"Release checkout has local changes: {root}")
    return root


@contextlib.contextmanager
def install_lock(parent):
    lock = parent / (".install-" + REVISION + ".lock")
    deadline = time.monotonic() + 15
    while True:
        try:
            lock.mkdir()
            break
        except FileExistsError:
            if time.monotonic() >= deadline:
                raise LauncherError(f"Another install may be running. If it has stopped, remove {lock}.")
            time.sleep(0.1)
    try:
        yield
    finally:
        lock.rmdir()


def install(source=None):
    check_pin()
    root = release_path()
    root.parent.mkdir(parents=True, exist_ok=True)
    with install_lock(root.parent):
        if root.exists() or root.is_symlink():
            return verify(root)
        if source is not None:
            source = Path(source).expanduser().resolve()
            if not source.is_dir():
                raise LauncherError(f"Local Git source does not exist: {source}")
        origin = str(source) if source is not None else REPOSITORY
        # The temporary checkout lives on the same filesystem as the release.
        with tempfile.TemporaryDirectory(prefix=".checkout-", dir=root.parent) as temp:
            checkout = Path(temp) / "repo"
            git("init", "-q", checkout)
            git("fetch", "--depth=1", "--no-tags", origin, REVISION, cwd=checkout)
            git("checkout", "--detach", "-q", "FETCH_HEAD", cwd=checkout)
            verify(checkout)
            # Never replace an existing directory, including an unrelated one.
            if root.exists() or root.is_symlink():
                raise LauncherError(f"Release path appeared during installation: {root}")
            checkout.rename(root)
    return root


def main(argv):
    try:
        if argv and argv[0] == "install":
            parser = argparse.ArgumentParser(prog="map.py install")
            parser.add_argument("--source", type=Path, help="Local Git repository to fetch the pinned commit from")
            options = parser.parse_args(argv[1:])
            print(install(options.source))
            return 0
        if argv == ["root"]:
            root = release_path()
            if not root.exists() and not root.is_symlink():
                raise LauncherError("pr-review-map is not installed. Run: python3 " + shlex.quote(str(Path(__file__).resolve())) + " install")
            print(verify(root))
            return 0
        root = release_path()
        if not root.exists() and not root.is_symlink():
            raise LauncherError("pr-review-map is not installed. Run: python3 " + shlex.quote(str(Path(__file__).resolve())) + " install")
        verify(root)
        # Do not read bytecode from a writable checkout, even when a cache
        # artifact is allowed to remain there. Propagate this to child Python
        # processes started by the app as well.
        env = {**os.environ, "PYTHONPYCACHEPREFIX": os.devnull, "PYTHONDONTWRITEBYTECODE": "1"}
        os.execve(sys.executable, [sys.executable, "-B", str(root / "bin" / "pr-review-map"), *argv], env)
    except (LauncherError, OSError, UnicodeError) as exc:
        print(f"pr-review-map launcher: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
