"""Generate context-free review inputs or capture two explicit, offline observations.

Only the capture subcommand invokes a probe, never the assembler or the viewer.
"""
import argparse
import json
from pathlib import Path
import re
import shlex
import subprocess
import tarfile
import tempfile

from scenarios import validate_image


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def commits(repo, revision):
    if not re.fullmatch(r"[a-f0-9]{4,64}\.\.[a-f0-9]{4,64}", revision):
        raise ValueError("use the base..tip commit IDs from the graph")
    return [git(repo, "rev-parse", "--verify", sha + "^{commit}").decode().strip()
            for sha in revision.split("..")]


def packet(args):
    """Use only the supplied requirements and raw Git patches. Never copy a PR summary."""
    args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    (args.out / "requirements.md").write_bytes(args.requirements.read_bytes())
    pins = {}
    for key, repo, revision in args.pr:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", key) or key in pins:
            raise ValueError("use unique, filename-safe PR keys")
        base, tip = commits(repo, revision)
        pins[key] = base + ".." + tip
        diff = git(repo, "diff", "--no-ext-diff", "--no-textconv", "--no-color", base, tip, "--")
        (args.out / (key + ".diff")).write_bytes(diff)
    (args.out / "revisions.json").write_text(json.dumps(pins, indent=2) + "\n", encoding="utf-8")


def observe(repo, sha, command, timeout):
    # No checkout, hooks, local edits, Git metadata or checked-in symlinks.
    # This separates snapshots, not permissions. Only run trusted probe commands.
    with tempfile.TemporaryDirectory(prefix="review-observation-") as tmp:
        with tempfile.TemporaryFile() as archive:
            subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", sha],
                           stdout=archive, check=True)
            archive.seek(0)
            with tarfile.open(fileobj=archive, mode="r:") as tar:
                for member in tar:
                    if member.isfile():
                        target = Path(tmp) / member.name
                        if not target.resolve().is_relative_to(Path(tmp).resolve()):
                            raise ValueError("unexpected archive path")
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(tar.extractfile(member).read())
        result = subprocess.run(command, cwd=tmp, stdin=subprocess.DEVNULL, capture_output=True,
                                timeout=timeout, check=True)
        if len(result.stdout) > 3_000_000:
            raise ValueError("probe output too large")
        row = json.loads(result.stdout)
        if not isinstance(row, dict) or set(row) - {"status", "observation", "png"}:
            raise ValueError("expected only status, observation and optional png")
        if row.get("status") not in ("passed", "failed", "absent"):
            raise ValueError("probe must explicitly report passed, failed or absent")
        value = row.get("observation")
        if isinstance(value, (dict, list)):
            value = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)
        if not isinstance(value, str) or not value.strip() or len(value) > 12000:
            raise ValueError("expected a short, sanitized observation")
        if "png" in row:
            validate_image(row["png"], "probe")
        return row["status"], value, row.get("png")


def capture(args):
    data = json.loads(args.scenarios.read_text(encoding="utf-8"))
    model = data["journey"]["v2"]
    if not 0 <= args.check < len(model["checks"]):
        raise ValueError("check index out of range")
    check = model["checks"][args.check]
    anchor = data["stories"][check["story"]]["steps"][check["step"]]
    key = anchor["ref"].split(":", 1)[0]
    base, tip = commits(args.repo, model["revisions"][key])
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command or args.out.exists() or base == tip:
        raise ValueError("provide a trusted probe, two distinct revisions and a fresh output path")
    prior, before, image1 = observe(args.repo, base, command, args.timeout)
    current, after, image2 = observe(args.repo, tip, command, args.timeout)
    if current == "absent" or bool(image1) != bool(image2):
        raise ValueError("missing after result or incomplete screenshot pair")
    record = dict(pr=key, base=base, tip=tip, kind=args.kind, prior=prior, current=current)
    if image1:
        record["images"] = [image1, image2]
    check.update(status=current, command=shlex.join([Path(arg).name if Path(arg).is_absolute() else arg for arg in command]), before=before, after=after,
                 evidence=args.evidence, capture=record)
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(data, output, ensure_ascii=False, indent=2)
        output.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    pack = sub.add_parser("packet", help="write raw diffs and requirements for a separate reviewer")
    pack.add_argument("--requirements", type=Path, required=True)
    pack.add_argument("--pr", nargs=3, action="append", metavar=("KEY", "REPO", "BASE..TIP"), required=True)
    pack.add_argument("--out", type=Path, required=True)
    pack.set_defaults(run=packet)
    cap = sub.add_parser("capture", help="run an explicit probe twice and write a NEW scenarios file")
    cap.add_argument("--repo", type=Path, required=True)
    cap.add_argument("--scenarios", type=Path, required=True)
    cap.add_argument("--check", type=int, required=True)
    cap.add_argument("--kind", choices=("test", "api", "database", "browser", "reproduction"), required=True)
    cap.add_argument("--evidence", required=True, help="what the probe measured and its limits")
    cap.add_argument("--out", type=Path, required=True)
    cap.add_argument("--timeout", type=int, default=60)
    cap.add_argument("command", nargs=argparse.REMAINDER)
    cap.set_defaults(run=capture)
    args = parser.parse_args()
    try:
        args.run(args)
    except (ValueError, KeyError, IndexError, OSError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
