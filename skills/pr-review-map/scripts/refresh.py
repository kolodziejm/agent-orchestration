#!/usr/bin/env python3
"""Rebuild a review map after its branches moved: build_graph -> gen_diffs -> assemble -> validate.

Usage:
  python3 refresh.py SCRATCH_DIR [--assemble-only]

SCRATCH_DIR holds review-map.json, which build_graph.py, gen_diffs.py, and
assemble.py write beside graphs.json with the inputs of their last run (see
scripts/manifest.py). refresh.py replays those runs with the same inputs: PR keys,
repositories, ranges, names, titles, repository labels, aliases, groups, overlay,
diff context and line cap, narrative, title, language, strings, target, output, and
the storage key, so read marks and review notes carry over. Branch names in the
ranges resolve to their current tips: fetch first. The repositories are only read
(rev-parse, merge-base, diff, show, ls-tree). It prints each PR's old -> new tip.

Before rebuilding it keeps the current build's tips and file fingerprints in
previous.json and passes them to assemble.py --previous: the page then shows what
changed since that version (new, changed, removed files), and the viewer clears read
marks of files whose change differs from the one that was read. A re-run that
changes nothing keeps the comparison from the last time something did.

A PR split into parts (build_graph.py --chunks, chunks.py) keeps its parts: commits
that arrived after the last part become a new part labelled "new since last version"
(in the page's language), so earlier parts, their read marks, and their notes stay as
they were; after a rebase or force-push every part's end is remapped to the commit
with the same patch-id, else the same subject, and refresh.py stops before rebuilding
anything when a part cannot be mapped (re-run chunks.py propose). The updated
chunks.json replaces the old one only when the data steps succeed, so it must lie in
SCRATCH_DIR too.

Tours (the overlay's `tours`, scripts/tours.py) follow their code: build_graph.py gets the
graphs.json it replaces as --previous, so a step whose code moved points at its new lines
("moved 12-30 → 18-36") and one whose code changed goes stale (a warning; the viewer then
opens the whole file), as does one whose file is gone from its side or shorter than its
lines; a step whose file left the PR is left out (a warning), and a tour with fewer than 3
steps left with it. None of these stops the refresh. The overlay is never rewritten: update
a step's lines there to keep the new place as authored.

Focus ranges (the overlay's `focus` on a risky or novel file, scripts/attention.py) do not follow their code: the line
numbers are the overlay's as written. A file that carries them and whose change differs from the previous build's is flagged
with a warning ("focus ranges may be stale"); update the ranges in the overlay.

The mode (assemble.py --mode self|review; a manifest without it is self) and the spot-check's size (assemble.py --spot-check N) are replayed from the manifest; the sample itself is seeded from the new tips,
so it changes with them. Reader verdicts live in the browser under the same storage key, keyed by risk and decision id and by
PR and path, so they survive a refresh; the narrative's ids are what keeps them attached.

PR contexts (assemble.py --context KEY=PATH, scripts/pr_context.py: the PR text, CI checks, and review threads; review mode) are
fetched again before anything is rebuilt, one `pr_context.py` run per recorded context (read-only `gh`, in the PR's repository),
so the CI block and the threads on the page are current. A fetch that fails keeps the previous file and warns; `--assemble-only`
does not fetch. Since your review: when `posted-<key>.json` (scripts/post_review.py) exists for a PR, refresh.py writes
`since-review.json` ({KEY: {sha, commits, files}}: `git rev-list --count reviewed..tip` and `git diff --name-only reviewed..tip`, read-only)
and assemble.py shows "Since your review at <sha>: N commits, M files" in the banner and a "since review" badge on those files.

Screenshots (assemble.py --screens, scripts/screens.py, references/screenshots.md) are replayed from the manifest; a
`screens.json` in SCRATCH_DIR that the manifest does not name yet is picked up too, so adding screenshots to an existing page
is: write screens.json, run `--assemble-only`, republish. When a PR's tip is no longer the one a pair was taken at, refresh.py
warns and the page marks that pair ("taken at <sha>, code changed since"); retake it and update its `tip`.

The narrative is never rewritten. The merge-order header (tip, files, +/- per PR, and the
parts of a split PR) is not part of it: assemble.py generates it from graphs.json, so it is
right after every refresh. When a tip moved, refresh.py warns that the narrative's claims
may be outdated and lists the lines of narrative.html that still show a PR's old tip or a
part's old end (the verification table names the SHA each row ran on). After editing the
narrative, `--assemble-only` assembles and validates again without rebuilding.

refresh.py trusts the manifest only so far: PR keys, repositories, and ranges must
pass manifest.check_pr (no leading "-", white space, or control characters), every
other value reaches the scripts as `--option=value` or is checked the same way, and
the files it writes (graphs.json, diffs.json, the page, previous.json) must lie in
SCRATCH_DIR unless --allow-outside is given. It still reads the inputs the manifest
names (overlay, narrative, scenarios, strings, template) wherever they are, so run it only on a
manifest you or your own scripts wrote. Python 3 standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # importing sibling scripts must not leave a __pycache__ in the skill
import attention  # noqa: E402
import chunks  # noqa: E402
import manifest  # noqa: E402
import screens  # noqa: E402
from gen_diffs import fingerprint  # noqa: E402

HERE = Path(__file__).resolve().parent
STRINGS = HERE.parent / "assets" / "strings.json"
PREVIOUS = "previous.json"
SINCE_REVIEW = "since-review.json"
FIXED_BASE = re.compile(r"^[0-9a-fA-F]{7,40}$")


def git(repo: str, *args: str) -> str | None:
    result = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return result.stdout.strip() if result.returncode == 0 else None


def tip_of(rng: str) -> str:
    return (rng.split("...", 1)[1] if "..." in rng else rng.split("..", 1)[1]) or "HEAD"


def resolve_tip(repo: str, rng: str) -> str | None:
    return git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{tip_of(rng)}^{{commit}}")


def step(script: str, args: list[str], names: dict[str, str] | None = None) -> str:
    """Run one pipeline script, echo its output indented (side-file paths shown by their final `names`), and stop on failure."""
    print(f"$ {script}")
    result = subprocess.run([sys.executable, str(HERE / script), *args], capture_output=True, text=True)
    for line in (result.stdout + result.stderr).splitlines():
        for side, final in (names or {}).items():
            line = line.replace(side, final)
        print(f"  {line}")
    if result.returncode != 0:
        raise SystemExit(f"{script} failed (exit {result.returncode}); the previous page is left as it was" if script != "validate.py"
                         else "validate.py failed; fix the page before publishing it")
    return result.stdout


def file_fingerprints(graph: dict, diffs: dict) -> dict[str, dict[str, str]]:
    """{PR key: {path: fp}} for every changed file; an entry from before `fp` existed is fingerprinted from its body."""
    owner = {node["id"]: pr["key"] for pr in graph.get("prs", []) for node in pr.get("nodes", [])}
    out: dict[str, dict[str, str]] = {pr["key"]: {} for pr in graph.get("prs", [])}
    for node_id, entries in diffs.items():
        key = owner.get(node_id)
        if key is None:
            continue
        for entry in entries:
            out[key][entry["path"]] = entry.get("fp") or fingerprint(entry.get("diff", ""))
    return out


def load_json(path: Path | None):
    if path is None or not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def summary(before: dict[str, dict[str, str]], after: dict[str, dict[str, str]]) -> tuple[int, int, int]:
    new = changed = removed = 0
    for key in sorted(set(before) | set(after)):
        old, cur = before.get(key, {}), after.get(key, {})
        new += sum(1 for p in cur if p not in old)
        changed += sum(1 for p in cur if p in old and old[p] != cur[p])
        removed += sum(1 for p in old if p not in cur)
    return new, changed, removed


def assemble_args(here: Path, section: dict, previous: Path | None) -> list[str]:
    """assemble.py's arguments, each as `--option=value` so no value can pass for an option."""
    scenarios = text(section, "scenarios") if section.get("scenarios") is not None else None
    values = {"graph": manifest.resolve(here, section["graph"]), "diffs": manifest.resolve(here, section["diffs"]),
              "narrative": manifest.resolve(here, section["narrative"]), "title": text(section, "title"),
              "lang": text(section, "lang", "en"), "target": text(section, "target", "artifact"),
              "storage-key": text(section, "storageKey"), "out": manifest.resolve(here, section["out"]),
              "strings": manifest.resolve(here, section.get("strings")), "template": manifest.resolve(here, section.get("template")),
              "previous": previous, "spot-check": spot_check(section), "screens": screens_file(here, section),
              "scenarios": manifest.resolve(here, scenarios),
              "mode": mode(section), "since-review": since_review_file(here)}
    return [f"--{name}={value}" for name, value in values.items() if value is not None] + [f"--context={key}={path}" for key, path in contexts_of(here, section)]


def contexts_of(here: Path, section: dict) -> list[tuple[str, Path]]:
    """The PR contexts assemble.py was given: [(PR key, path)] from the manifest's [[KEY, path]] pairs."""
    pairs = section.get("contexts") or []
    if not isinstance(pairs, list) or not all(isinstance(p, list) and len(p) == 2 and isinstance(p[0], str) and manifest.KEY.fullmatch(p[0])
                                              and isinstance(p[1], str) and p[1] and not re.search(r"[\x00-\x1f\x7f]", p[1]) for p in pairs):
        raise SystemExit(f"{manifest.NAME}: assemble contexts must be a list of [KEY, path]")
    return [(key, manifest.resolve(here, path)) for key, path in pairs]


def since_review_file(here: Path) -> Path | None:
    """since-review.json when refresh.py wrote one (assemble.py shows what happened since the last posted review), else None."""
    path = here / SINCE_REVIEW
    return path if path.is_file() else None


def refetch_contexts(here: Path, asm: dict, build: dict) -> list[str]:
    """Run pr_context.py again for every recorded context and swap the file in; a failed fetch keeps the old file. Returns warnings."""
    warnings = []
    repos = {pr["key"]: pr["repo"] for pr in build.get("prs", []) if isinstance(pr, dict) and "key" in pr and "repo" in pr}
    for key, path in contexts_of(here, asm):
        old = load_json_safe(path)
        number = old.get("number") if isinstance(old, dict) else None
        if key not in repos or not (isinstance(number, int) and not isinstance(number, bool) and number > 0):
            warnings.append(f"PR {key}: cannot fetch its context again ({'no repository recorded for it' if key not in repos else f'{path.name} has no PR number'}); "
                            "kept the previous file")
            continue
        side = path.with_name(path.name + ".new")
        result = subprocess.run([sys.executable, str(HERE / "pr_context.py"), "--repo", repos[key], "--pr", str(number), "--key", key, "--out", str(side)],
                                capture_output=True, text=True)
        if result.returncode != 0:
            side.unlink(missing_ok=True)
            reason = (result.stderr or result.stdout).strip().splitlines()
            warnings.append(f"PR {key}: could not fetch its context again, kept {path.name} (CI and threads may be out of date): {reason[0] if reason else 'no output'}")
            continue
        side.replace(path)
        print(f"PR {key}: context fetched again ({result.stdout.strip().splitlines()[-1] if result.stdout.strip() else path.name})")
    return warnings


def load_json_safe(path: Path):
    try:
        return load_json(path)
    except (OSError, ValueError):
        return None


def since_review(here: Path, build: dict, tips: dict[str, str]) -> list[str]:
    """Write since-review.json for each PR with a posted-<key>.json (else remove it); returns warnings. `tips` are the PRs' new tips."""
    repos = {pr["key"]: pr["repo"] for pr in build.get("prs", []) if isinstance(pr, dict) and "key" in pr and "repo" in pr}
    out, warnings = {}, []
    for key in sorted(repos):
        posted = load_json_safe(here / f"posted-{key}.json")
        sha = posted.get("tip") if isinstance(posted, dict) else None
        if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-fA-F]{7,40}", sha) or key not in tips:
            continue
        count = git(repos[key], "rev-list", "--count", f"{sha}..{tips[key]}")
        names = git(repos[key], "diff", "--name-only", f"{sha}..{tips[key]}")
        if count is None or names is None or not count.isdigit():
            warnings.append(f"PR {key}: cannot compare the tip with your review at {sha[:7]} (is that commit fetched?); no \"since review\" mark")
            continue
        out[key] = {"sha": sha, "commits": int(count), "files": sorted(n for n in names.splitlines() if n)}
        print(f"PR {key}: since your review at {sha[:7]}: {out[key]['commits']} commits, {len(out[key]['files'])} files")
    path = here / SINCE_REVIEW
    if out:
        path.write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    else:
        path.unlink(missing_ok=True)
    return warnings


def screens_file(here: Path, section: dict) -> Path | None:
    """The screens.json assemble.py was given, else the one beside review-map.json (added after the first build), else None."""
    recorded = section.get("screens")
    if recorded is not None and not isinstance(recorded, str):
        raise SystemExit(f"{manifest.NAME}: screens must be a path, not {recorded!r}")
    if recorded:
        return manifest.resolve(here, recorded)
    beside = here / "screens.json"
    return beside if beside.is_file() else None


def screens_warnings(here: Path, asm: dict, graph: dict | None) -> list[str]:
    """One warning per PR whose tip moved since pairs of screenshots were taken (their `tip` differs from the PR's now)."""
    path = screens_file(here, asm)
    if path is None or graph is None or not path.is_file():
        return []
    try:
        items = screens.load(path)
    except SystemExit:
        return []
    stale = screens.stale_ids(items, screens.tips_of(graph))
    by_pr: dict[str, list[str]] = {}
    tips = screens.tips_of(graph)
    for item in items:
        if isinstance(item, dict) and str(item.get("id")) in stale:
            by_pr.setdefault(str(item.get("pr")), []).append(f"{item.get('id')} ({str(item.get('tip'))[:7]})")
    return [f"PR {key}: tip is now {tips[key][:7]}, so the screenshots {', '.join(ids)} predate the code; retake them and update their tip "
            "in screens.json (the page marks them \"code changed since\")" for key, ids in by_pr.items()]


def mode(section: dict) -> str:
    """The mode the manifest recorded for assemble.py (a manifest from before modes: self)."""
    value = section.get("mode", "self")
    if value not in manifest.MODES:
        raise SystemExit(f"{manifest.NAME}: mode must be one of {', '.join(manifest.MODES)}, not {value!r}")
    return value


def spot_check(section: dict) -> int | None:
    """The spot-check size the manifest recorded for assemble.py (None for a manifest from before it: the default)."""
    value = section.get("spotCheck")
    if value is not None and not (isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= attention.SPOT_MAX):
        raise SystemExit(f"{manifest.NAME}: spotCheck must be an integer from 0 to {attention.SPOT_MAX}, not {value!r}")
    return value


def text(section: dict, name: str, default: str | None = None) -> str:
    """A manifest string, refused when it holds a control character (it goes on a command line)."""
    value = section.get(name, default)
    if not isinstance(value, str) or re.search(r"[\x00-\x1f\x7f]", value):
        raise SystemExit(f"{manifest.NAME}: {name} must be a string without control characters, not {value!r}")
    return value


def pair_args(flag: str, pairs) -> list[str]:
    """`flag KEY VALUE` for each manifest pair; a VALUE starting with "-" would be read as an option, so it is refused."""
    out = []
    for item in pairs or []:
        if not (isinstance(item, list) and len(item) == 2 and all(isinstance(v, str) for v in item)) \
                or not manifest.KEY.fullmatch(item[0]) or item[1].startswith("-") or re.search(r"[\x00-\x1f\x7f]", item[1]):
            raise SystemExit(f"{manifest.NAME}: {flag} entry {item!r} must be [KEY, value] with a value that does not start with '-'")
        out += [flag, *item]
    return out


def sha_lines(name: str, lines: list[str], sha: str) -> list[str]:
    """`name:line` for each line that shows `sha` (any abbreviation of at least 7 hex digits)."""
    hits = []
    for number, line in enumerate(lines, 1):
        if any(sha.startswith(match.group(0)) for match in re.finditer(r"\b[0-9a-f]{7,40}\b", line)):
            hits.append(f"{name}:{number}")
    return hits


def narrative_warnings(narrative: Path | None, moved: list[tuple[str, str, str]],
                       ends: list[tuple[str, str, str, str]] = ()) -> list[str]:
    """Where narrative.html still shows a moved PR's old tip, or (`ends`: parent, part key, old end, new end) a part's old
    end: a claim bound to that SHA, such as a verification row, no longer describes the new tip."""
    text = narrative.read_text(encoding="utf-8") if narrative and narrative.is_file() else ""
    lines = text.splitlines()
    name = narrative.name if narrative else "narrative.html"
    out = []
    for key, old, new in moved:
        hits = sha_lines(name, lines, old) if old else []
        if hits:
            out.append(f"PR {key}: tip {old[:7]} -> {new[:7]}; the narrative still shows the old tip at {', '.join(hits)}")
    for parent, part, old, new in ends:
        hits = sha_lines(name, lines, old)
        if hits:
            out.append(f"PR {parent}: part {part} now ends at {new[:7]}, not {old[:7]}; the narrative still shows {old[:7]} at {', '.join(hits)}")
    return out


def new_part_label(here: Path, asm: dict) -> str:
    """The label of a part refresh.py adds: the page language's `chunkNewPart` string (--strings overrides it)."""
    try:
        catalog = json.loads(STRINGS.read_text(encoding="utf-8"))
        lang = asm.get("lang") if isinstance(asm.get("lang"), str) else "en"
        label = (catalog.get(lang) or catalog["en"]).get("chunkNewPart", "new since last version")
        extra = manifest.resolve(here, asm.get("strings")) if isinstance(asm.get("strings"), str) else None
        if extra is not None and extra.is_file():
            label = json.loads(extra.read_text(encoding="utf-8")).get("chunkNewPart", label)
    except (OSError, ValueError, AttributeError, KeyError):
        label = "new since last version"
    return label if chunks.text_ok(label) else "new since last version"


def previous_file(here: Path, asm: dict) -> Path | None:
    """The comparison to embed: refresh.py's previous.json, else the one assemble.py was last given."""
    for path in (here / PREVIOUS, manifest.resolve(here, asm.get("previous"))):
        if path is not None and path.is_file():
            return path
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("directory", type=Path, help="the scratch directory with review-map.json")
    parser.add_argument("--assemble-only", action="store_true", help="assemble and validate again without rebuilding the data")
    parser.add_argument("--allow-outside", action="store_true",
                        help="let the manifest's outputs (graph, diffs, page) lie outside the directory")
    args = parser.parse_args()
    here = args.directory.resolve()
    data = manifest.read(here)
    if not data:
        raise SystemExit(f"no {manifest.NAME} in {here}; build the map once with build_graph.py, gen_diffs.py, and assemble.py")
    sections = ("assemble",) if args.assemble_only else ("build_graph", "gen_diffs", "assemble")
    missing = [name for name in sections if not isinstance(data.get(name), dict)]
    if missing:
        raise SystemExit(f"{manifest.NAME} has no record of {', '.join(missing)}; run those scripts once with their outputs in {here}")
    build, gen, asm = data.get("build_graph", {}), data.get("gen_diffs", {}), data["assemble"]
    out = manifest.resolve(here, asm["out"])
    split = build.get("chunks") or [] if not args.assemble_only else []
    if not isinstance(split, list) or not all(isinstance(e, dict) and isinstance(e.get("path"), str) for e in split):
        raise SystemExit(f"{manifest.NAME}: build_graph chunks must be a list of {{path, parent, tip}}")
    chunk_paths = [manifest.resolve(here, entry["path"]) for entry in split]
    contexts = contexts_of(here, asm)
    writes = [out] + ([] if args.assemble_only else [manifest.resolve(here, build["out"]), manifest.resolve(here, gen["out"]), *chunk_paths, *(p for _, p in contexts)])
    outside = [str(path) for path in writes if not manifest.inside(here, path)]
    if outside and not args.allow_outside:
        raise SystemExit(f"{manifest.NAME} would write outside {here}: {', '.join(outside)}; "
                         "pass --allow-outside if you wrote that manifest yourself")
    for pr in ([] if args.assemble_only else build["prs"] + gen["prs"]):
        manifest.check_pr(pr["key"], pr["repo"], pr["range"])
    if args.assemble_only:
        step("assemble.py", assemble_args(here, asm, previous_file(here, asm)))
        step("validate.py", ["--", str(out)])
        for line in screens_warnings(here, asm, load_json(manifest.resolve(here, asm["graph"]))):
            print(f"warning: {line}")
        return 0

    graph_path, diffs_path = manifest.resolve(here, build["out"]), manifest.resolve(here, gen["out"])
    if (manifest.resolve(here, gen["graph"]).resolve() != graph_path.resolve()
            or manifest.resolve(here, asm["graph"]).resolve() != graph_path.resolve()
            or manifest.resolve(here, asm["diffs"]).resolve() != diffs_path.resolve()):
        raise SystemExit(f"{manifest.NAME} records runs over different files (graph {build['out']}, gen_diffs {gen['graph']} -> "
                         f"{gen['out']}, assemble {asm['graph']} + {asm['diffs']}); run the three scripts once over the same files")
    if [p["key"] for p in gen["prs"]] != [p["key"] for p in build["prs"]]:
        raise SystemExit(f"{manifest.NAME}: build_graph and gen_diffs list different PRs; run both once with the same --pr list")
    if [str(path.resolve()) for path in chunk_paths] != [str(manifest.resolve(here, p).resolve()) for p in gen.get("chunks") or [] if isinstance(p, str)]:
        raise SystemExit(f"{manifest.NAME}: build_graph and gen_diffs split different PRs into parts; run both once with the same --chunks")

    warnings = refetch_contexts(here, asm, build)
    old_graph, old_diffs = load_json(graph_path), load_json(diffs_path)
    old_files = file_fingerprints(old_graph, old_diffs) if old_graph and old_diffs else None
    old_tips = dict(build.get("tips", {}))
    new_tips, moved = {}, []
    # Parts first: a part that cannot be mapped stops here, before anything is rebuilt or written.
    label = new_part_label(here, asm)
    chunked, side_chunks, side_data, split_after, ends, chunk_tips = set(), {}, {}, [], [], {}
    for entry, path in zip(split, chunk_paths):
        before_data = chunks.load(path)
        parent = before_data["parent"]
        chunked.add(parent["key"])
        tip = resolve_tip(parent["repo"], parent["range"])
        if not tip:
            raise SystemExit(f"PR {parent['key']}: cannot resolve {tip_of(parent['range'])!r} in {parent['repo']}; fetch it or fix the range")
        chunk_tips[parent["key"]] = tip
        old = entry.get("tip") if isinstance(entry.get("tip"), str) else ""
        after_data, messages, remapped = chunks.advance(before_data, tip, label, str(path))
        print(f"PR {parent['key']} ({len(after_data['parts'])} parts): {old[:7] or '?'} -> {tip[:7]}" + ("" if old != tip else " (unchanged)"))
        for message in messages:
            print(f"  {message}")
        if old != tip:
            moved.append((parent["key"], old, tip))
        left = parent["range"].split("..", 1)[0]
        if "..." not in parent["range"] and FIXED_BASE.match(left) and git(parent["repo"], "merge-base", "--is-ancestor", "--end-of-options", left, tip) is None:
            warnings.append(f"PR {parent['key']}: its range starts at the fixed commit {left}, which is no longer an ancestor of the tip "
                            f"(rebased?); give chunks.json a new range and re-run chunks.py propose")
        ends += [(parent["key"], key, was, now) for key, was, now in remapped]
        if after_data is not before_data:
            # Written only inside the guarded build below, so a stop before it (or in it) leaves no .new file behind.
            side_chunks[path] = path.with_name(path.name + ".new")
            side_data[path] = after_data
        split_after.append({**entry, "tip": tip})
    for pr in build["prs"]:
        if pr["key"] in chunked:
            continue  # it marks where the parts go; the parts carry its tip
        tip = resolve_tip(pr["repo"], pr["range"])
        if not tip:
            raise SystemExit(f"PR {pr['key']}: cannot resolve {tip_of(pr['range'])!r} in {pr['repo']}; fetch it or fix the range")
        new_tips[pr["key"]] = tip
        old = old_tips.get(pr["key"], "")
        print(f"PR {pr['key']}: {old[:7] or '?'} -> {tip[:7]}" + ("" if old != tip else " (unchanged)"))
        if old != tip:
            moved.append((pr["key"], old, tip))
        left = pr["range"].split("..", 1)[0]
        if ".." in pr["range"] and "..." not in pr["range"] and FIXED_BASE.match(left) \
                and git(pr["repo"], "merge-base", "--is-ancestor", "--end-of-options", left, tip) is None:
            warnings.append(f"PR {pr['key']}: its range starts at the fixed commit {left}, which is no longer an ancestor of "
                            f"the tip (rebased?); re-run build_graph.py and gen_diffs.py with a new range")

    # Build into side files and swap them in only when both steps succeed, so a failure leaves the last good data.
    new_graph_path, new_diffs_path = graph_path.with_name(graph_path.name + ".new"), diffs_path.with_name(diffs_path.name + ".new")
    build_args = [f"--out={new_graph_path}", "--no-manifest"] + ([f"--previous={graph_path}"] if graph_path.is_file() else [])
    for pr in build["prs"]:
        build_args += ["--pr", pr["key"], pr["repo"], pr["range"]]
    for flag, name in (("--name", "names"), ("--title", "titles"), ("--repo", "repos")):
        build_args += pair_args(flag, build.get(name))
    for alias in build.get("aliases", []):
        build_args.append(f"--alias={text({'alias': alias}, 'alias')}")
    for flag, name in (("--groups", "groups"), ("--overlay", "overlay")):
        if build.get(name):
            build_args.append(f"{flag}={manifest.resolve(here, build[name])}")
    build_args += [f"--chunks={side_chunks.get(path, path)}" for path in chunk_paths]
    if build.get("noDefaultGroups") is True:
        build_args.append("--no-default-groups")
    context, max_lines = gen.get("context", 4), gen.get("maxLines", 2000)
    if not (isinstance(context, int) and isinstance(max_lines, int) and context >= 0 and max_lines > 0):
        raise SystemExit(f"{manifest.NAME}: gen_diffs context and maxLines must be non-negative integers")
    diff_args = [f"--graph={new_graph_path}", f"--out={new_diffs_path}", "--no-manifest", f"--context={context}", f"--max-lines={max_lines}"]
    for pr in gen["prs"]:
        diff_args += ["--pr", pr["key"], pr["repo"], pr["range"]]
    if gen.get("strict") is True:
        diff_args.append("--strict")
    diff_args += [f"--chunks={side_chunks.get(path, path)}" for path in chunk_paths]
    try:
        for path, side in side_chunks.items():
            side.write_text(json.dumps(side_data[path], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        names = {str(new_graph_path): str(graph_path), str(new_diffs_path): str(diffs_path),
                 **{str(side): str(path) for path, side in side_chunks.items()}}
        step("build_graph.py", build_args, names)
        step("gen_diffs.py", diff_args, names)
    except BaseException:
        new_graph_path.unlink(missing_ok=True)
        new_diffs_path.unlink(missing_ok=True)
        for side in side_chunks.values():
            side.unlink(missing_ok=True)
        raise
    new_graph_path.replace(graph_path)
    new_diffs_path.replace(diffs_path)
    for path, side in side_chunks.items():
        side.replace(path)
    manifest.record(here, "build_graph", {**build, "tips": new_tips, **({"chunks": split_after} if split else {})})

    new_graph, new_diffs = load_json(graph_path), load_json(diffs_path)
    new_files = file_fingerprints(new_graph, new_diffs)
    kept = previous_file(here, asm)
    if old_files is not None:
        for key, path in attention.stale_focus(new_graph, old_files, new_files):
            warnings.append(f"PR {key}: {path} changed since the last build and carries focus ranges: they may be stale "
                            "(refresh.py does not move them); check the overlay's focus lines")
    if old_files is None:
        previous = kept
    elif old_files == new_files and not moved and kept is not None:
        previous = kept
        print("nothing changed since the last build; the page keeps its comparison with the version before")
    else:
        # The build being replaced becomes the comparison, with its own generation as its page records it (whichever way
        # that page was built); assemble.py numbers the new page above it.
        previous = here / PREVIOUS
        short = {pr["key"]: pr.get("tip", "") for pr in old_graph.get("prs", [])}
        replaced = manifest.history([out])
        current = replaced[0] if replaced else 0
        previous.write_text(json.dumps({"generation": current, "tips": short, "files": old_files}, ensure_ascii=False, indent=1,
                                       sort_keys=True) + "\n", encoding="utf-8")
    warnings += since_review(here, build, {**new_tips, **chunk_tips})
    step("assemble.py", assemble_args(here, asm, previous))
    step("validate.py", ["--", str(out)])

    if previous is not None:
        before = load_json(previous).get("files", {})
        new, changed, removed = summary(before, new_files)
        print(f"changed since the previous version: {new + changed + removed} files ({new} new, {changed} changed, {removed} removed)")
    if moved:
        narrative = manifest.resolve(here, asm["narrative"])
        if asm.get("scenarios"):
            print(f"warning: recheck the explanations, recommendations, and test results in {asm['scenarios']} "
                  "against the new tips before publishing")
        print(f"warning: the branches moved, so claims in {narrative.name} (file:line references, behaviour, verified "
              f"checks) may be outdated; update it, then run: python3 {Path(__file__).resolve()} {here} --assemble-only")
        for line in narrative_warnings(narrative, moved, ends):
            print(f"warning: {line}")
    warnings += screens_warnings(here, asm, new_graph)
    for line in warnings:
        print(f"warning: {line}")
    print(f"refreshed {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
