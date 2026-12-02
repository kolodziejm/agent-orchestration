#!/usr/bin/env python3
"""Post the review made on a review map to GitHub: one review with line comments, then edits and additions on later runs.

  post_review.py --scratch $SCRATCH --review $SCRATCH/review-KEY.json [--dry-run]

OUTWARD-FACING. This writes to somebody else's pull request. Run it with --dry-run first, show the user what it prints (the
event, the body, every comment and where it lands), and run it without --dry-run only after they have confirmed. Never post
on your own initiative.

--review is the JSON the page's "Copy for GitHub" button copies:

  {"schema": 1, "prKey": KEY, "tip": SHA, "event": "APPROVE" | "REQUEST_CHANGES" | "COMMENT", "body": MARKDOWN,
   "comments": [{"noteId", "path", "line", "startLine"?, "side": "LEFT" | "RIGHT", "body"}]}

The owner, repository, and pull request number come from the PR's context file (`context-KEY.json` of pr_context.py: the one
review-map.json records for KEY, else `$SCRATCH/context-KEY.json`) and are checked before they reach a gh command line.

Before anything else the live head of the PR is read (`gh pr view`, read-only): when it is no longer `tip` the script refuses
and exits 1 (refresh the map first: the line numbers belong to `tip`). A comment whose line is not inside the diff GitHub shows
(the hunks of diffs.json: a changed line and the three lines around it, on its side) cannot be a line comment; it goes into the
review body as `path:line`. --dry-run prints the event, the body, and each comment (and what a later run would do with it) and
posts nothing.

Without --dry-run, the first run posts one review (`POST repos/O/R/pulls/N/reviews`, `commit_id` = the live head, which is
`tip`) and records `{"reviewId", "tip", "comments": {noteId: {"id": commentId, "bodyHash"}}}` in `$SCRATCH/posted-KEY.json`. A
later run reads that file: a comment whose text changed is edited in place (`PATCH repos/O/R/pulls/comments/ID`; only the text,
GitHub does not move a comment), an unchanged one is skipped, and the new ones are posted together in a new review (its body is
the review body when that changed, else a short line; a comment outside the diff goes into it). The event, body, and the lines
of a posted review are not changed afterwards. refresh.py reads the same file for "since your review". Arguments to `gh` are
always a list (no shell); text goes in as JSON on stdin. Python 3 standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import manifest  # noqa: E402
import pr_context  # noqa: E402

EVENTS = ("APPROVE", "REQUEST_CHANGES", "COMMENT")
NOTE_ID = re.compile(r"[A-Za-z0-9_.-]{1,64}")
TIMEOUT = 120
CONTEXT_LINES = 3  # lines of context GitHub shows around a change
OUTSIDE = "Comments on lines outside the diff"
FOLLOW_UP = "Further comments."
HASH = 16


class Refused(Exception):
    """A reason nothing was posted, said once to the user."""


def gh(args: list[str], payload: object = None) -> object:
    """Run `gh` with `args` (a list, no shell), `payload` as JSON on stdin, and return its JSON output."""
    if not shutil.which("gh"):
        raise Refused("the GitHub CLI (gh) is not installed or not on PATH")
    try:
        result = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=TIMEOUT,
                                input=None if payload is None else json.dumps(payload))
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Refused(f"gh {' '.join(args[:2])} could not run: {error}") from error
    if result.returncode:
        detail = (result.stderr or result.stdout).strip().splitlines()
        raise Refused(f"gh {' '.join(args[:2])} failed ({result.returncode}): {detail[0] if detail else 'no output'}")
    try:
        return json.loads(result.stdout) if result.stdout.strip() else {}
    except ValueError as error:
        raise Refused(f"gh {' '.join(args[:2])} printed something that is not JSON: {error}") from error


def body_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:HASH]


def int_ok(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def read_review(path: Path) -> dict:
    """The review file, checked; SystemExit names the first problem."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit(f"{path}: cannot read the review: {error}") from error
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise SystemExit(f'{path}: not a review ({{"schema": 1, "prKey", "tip", "event", "body", "comments"}}); copy it with "Copy for GitHub"')
    problems = []
    if not isinstance(data.get("prKey"), str) or not manifest.KEY.fullmatch(data["prKey"]):
        problems.append("prKey must be a PR key")
    if not isinstance(data.get("tip"), str) or not re.fullmatch(r"[0-9a-fA-F]{7,40}", data["tip"]):
        problems.append("tip must be a commit id of 7 to 40 hex digits")
    if data.get("event") not in EVENTS:
        problems.append(f"event must be one of {', '.join(EVENTS)}")
    if not isinstance(data.get("body"), str):
        problems.append("body must be a string")
    seen: set[str] = set()
    comments = data.get("comments")
    if not isinstance(comments, list):
        problems.append("comments must be a list")
        comments = []
    for index, item in enumerate(comments):
        where = f"comments[{index}]"
        if not isinstance(item, dict):
            problems.append(f"{where} must be an object")
            continue
        if not isinstance(item.get("noteId"), str) or not NOTE_ID.fullmatch(item["noteId"]) or item["noteId"] in seen:
            problems.append(f"{where}.noteId must be a unique id of letters, digits, '_', '-', or '.'")
        else:
            seen.add(item["noteId"])
        if not isinstance(item.get("path"), str) or not item["path"] or re.search(r"[\x00-\x1f\x7f]", item["path"]):
            problems.append(f"{where}.path must be a path")
        if not int_ok(item.get("line")):
            problems.append(f"{where}.line must be a positive integer")
        if "startLine" in item and not (int_ok(item["startLine"]) and int_ok(item.get("line")) and item["startLine"] < item["line"]):
            problems.append(f"{where}.startLine must be a positive integer below line")
        if item.get("side") not in ("LEFT", "RIGHT"):
            problems.append(f"{where}.side must be LEFT or RIGHT")
        if not isinstance(item.get("body"), str) or not item["body"].strip():
            problems.append(f"{where}.body must be text")
    if problems:
        raise SystemExit(f"{path}: " + "; ".join(problems[:6]))
    return data


def diff_lines(diff: str) -> tuple[set[int], set[int]]:
    """(old lines, new lines) GitHub's diff of this text shows: each changed line and the CONTEXT_LINES unchanged rows around it."""
    old: set[int] = set()
    new: set[int] = set()
    hunks: list[list[tuple[str, int | None, int | None]]] = []
    ro = rn = 0
    ol = nl = 0
    for line in diff.split("\n"):
        header = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
        if header:
            ol, nl = int(header.group(1)), int(header.group(3))
            ro = int(header.group(2)) if header.group(2) is not None else 1
            rn = int(header.group(4)) if header.group(4) is not None else 1
            hunks.append([])
        elif not hunks or line.startswith("\\"):
            continue
        elif line.startswith("-") and ro > 0:
            hunks[-1].append(("del", ol, None))
            ol += 1
            ro -= 1
        elif line.startswith("+") and rn > 0:
            hunks[-1].append(("add", None, nl))
            nl += 1
            rn -= 1
        elif ro > 0 and rn > 0:
            hunks[-1].append(("ctx", ol, nl))
            ol += 1
            nl += 1
            ro -= 1
            rn -= 1
    for rows in hunks:
        changed = [i for i, row in enumerate(rows) if row[0] != "ctx"]
        for i, (kind, o, n) in enumerate(rows):
            if kind != "ctx" or any(abs(i - c) <= CONTEXT_LINES for c in changed):
                if o is not None:
                    old.add(o)
                if n is not None:
                    new.add(n)
    return old, new


def diff_index(scratch: Path, key: str) -> dict[tuple[str, str], set[int]]:
    """{(path, "LEFT" | "RIGHT"): lines the diff shows} for the PR (or all parts of a split PR) `key`, from graphs.json and diffs.json."""
    data = manifest.read(scratch)
    try:
        graph = json.loads(manifest.resolve(scratch, data["build_graph"]["out"]).read_text(encoding="utf-8"))
        diffs = json.loads(manifest.resolve(scratch, data["gen_diffs"]["out"]).read_text(encoding="utf-8"))
    except (KeyError, TypeError, OSError, ValueError) as error:
        raise SystemExit(f"cannot read graphs.json and diffs.json named by {manifest.NAME} in {scratch}: {error}") from error
    parents = {p["key"]: p.get("parts") or [] for p in graph.get("parents") or [] if isinstance(p, dict) and "key" in p}
    keys = set(parents.get(key) or [key])
    prs = [pr for pr in graph.get("prs") or [] if isinstance(pr, dict) and pr.get("key") in keys]
    if not prs:
        raise SystemExit(f"PR {key} is not in graphs.json ({', '.join(str(p.get('key')) for p in graph.get('prs') or [])})")
    index: dict[tuple[str, str], set[int]] = {}
    for pr in prs:
        for node in pr.get("nodes") or []:
            for entry in diffs.get(node.get("id")) or []:
                if not isinstance(entry, dict) or entry.get("moved") or entry.get("binary") or not isinstance(entry.get("path"), str):
                    continue
                texts = [entry.get("diff")] + [entry["whole"].get("diff")] if isinstance(entry.get("whole"), dict) else [entry.get("diff")]
                for text in texts:
                    if isinstance(text, str):
                        old, new = diff_lines(text)
                        index.setdefault((entry["path"], "LEFT"), set()).update(old)
                        index.setdefault((entry["path"], "RIGHT"), set()).update(new)
    return index


def in_diff(comment: dict, index: dict[tuple[str, str], set[int]]) -> bool:
    """Whether every line of the comment (startLine..line) is a line GitHub's diff shows on the comment's side."""
    shown = index.get((comment["path"], comment["side"]), set())
    return all(n in shown for n in range(comment.get("startLine", comment["line"]), comment["line"] + 1))


def location(comment: dict) -> str:
    lines = f"{comment['startLine']}-{comment['line']}" if "startLine" in comment else str(comment["line"])
    return f"{comment['path']}:{lines}" + (" (old side)" if comment["side"] == "LEFT" else "")


def body_section(items: list[dict]) -> str:
    """The review body's list of comments that could not be line comments: `path:line` and the text, the text indented."""
    out = [f"**{OUTSIDE}**", ""]
    for item in items:
        text = item["body"].strip().replace("\r\n", "\n").split("\n")
        out.append(f"- `{location(item)}`: " + text[0])
        out.extend(("  " + line) if line else "" for line in text[1:])
    return "\n".join(out)


def api_comment(item: dict) -> dict:
    out = {"path": item["path"], "line": item["line"], "side": item["side"], "body": item["body"]}
    if "startLine" in item:
        out["start_line"] = item["startLine"]
        out["start_side"] = item["side"]
    return out


def posted_path(scratch: Path, key: str) -> Path:
    return scratch / f"posted-{key}.json"


def read_posted(path: Path) -> dict | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit(f"{path} is not valid JSON: {error}; fix or remove it") from error
    if not isinstance(data, dict) or not isinstance(data.get("comments"), dict) or not isinstance(data.get("tip"), str):
        raise SystemExit(f'{path} must be {{"reviewId", "tip", "comments": {{noteId: {{"id", "bodyHash"}}}}}}')
    return data


def write_posted(path: Path, data: dict) -> None:
    temp = path.with_name(path.name + ".new")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temp, path)


def context_file(scratch: Path, key: str) -> Path:
    """The context of PR `key`: the path review-map.json records for it, else $SCRATCH/context-KEY.json."""
    section = manifest.read(scratch).get("assemble")
    for pair in section.get("contexts") or [] if isinstance(section, dict) else []:
        if isinstance(pair, list) and len(pair) == 2 and pair[0] == key and isinstance(pair[1], str):
            return manifest.resolve(scratch, pair[1])
    return scratch / f"context-{key}.json"


def plan(review: dict, posted: dict | None, index: dict) -> dict:
    """What a run would do: the comments as line comments (new), edits of changed ones, the unchanged, and those moved to the body."""
    comments = review["comments"]
    done = posted["comments"] if posted else {}
    out = {"new": [], "edit": [], "same": [], "body": [], "stale": []}
    for item in comments:
        known = done.get(item["noteId"])
        digest = body_hash(item["body"])
        if isinstance(known, dict) and known.get("id") is not None:
            out["same" if known.get("bodyHash") == digest else "edit"].append(item)
        elif isinstance(known, dict) and known.get("bodyHash") == digest:
            out["same"].append(item)  # it went into the body of a review already posted
        elif in_diff(item, index):
            out["new"].append(item)
        else:
            out["body"].append(item)
    out["stale"] = [note for note in done if note not in {c["noteId"] for c in comments}]
    return out


def describe(review: dict, ctx: dict, head: str, posted: dict | None, todo: dict) -> list[str]:
    """The dry run's text: where it goes, the event, the body (a first review), and each comment with what a run does with it."""
    lines = [f"PR {ctx['owner']}/{ctx['repo']}#{ctx['number']} (map key {review['prKey']}): the head is {head[:12]}, the review's tip {review['tip'][:12]}",
             f"event: {review['event']}"]
    body = review["body"].strip()
    if todo["body"]:
        body = (body + "\n\n" if body else "") + body_section(todo["body"])
    if posted is None:
        lines.append(f"first review; body ({len(body)} characters):" if body else "first review; the body is empty")
        lines += ["  | " + line for line in body.split("\n")] if body else []
    else:
        lines.append(f"a later run: review {posted.get('reviewId')} was posted at {str(posted.get('tip'))[:12]}; its body is left as it is")
    lines.append(f"line comments: {len(todo['new'])} to post, {len(todo['edit'])} to edit, {len(todo['same'])} unchanged, {len(todo['body'])} outside the diff (in the body)")
    for label, key in (("new", "new"), ("edit", "edit"), ("unchanged", "same"), ("in body", "body")):
        for item in todo[key]:
            text = item["body"].strip().split("\n")
            lines.append(f"  [{label}] {location(item)}: {text[0]}" + (" ..." if len(text) > 1 else ""))
    if todo["stale"]:
        lines.append(f"  note: {len(todo['stale'])} posted comment(s) have no note in this file and are left on GitHub: {', '.join(todo['stale'][:5])}")
    return lines


def run(scratch: Path, review_file: Path, dry: bool) -> int:
    review = read_review(review_file)
    key = review["prKey"]
    ctx = pr_context.load(context_file(scratch, key))
    if ctx["key"] != key:
        raise Refused(f"the context file is PR {ctx['key']}'s, not {key}'s")
    repo = f"{ctx['owner']}/{ctx['repo']}"
    live = gh(["pr", "view", str(ctx["number"]), "--repo", repo, "--json", "headRefOid"])
    head = live.get("headRefOid") if isinstance(live, dict) else None
    if not isinstance(head, str) or not re.fullmatch(r"[0-9a-fA-F]{7,64}", head):
        raise Refused("gh pr view did not report the head commit")
    if not head.lower().startswith(review["tip"].lower()):
        raise Refused(f"the PR head is {head[:12]}, not the review's tip {review['tip'][:12]}: the line numbers belong to the old commit; "
                      "refresh the map (refresh.py), update the notes, and copy the review again")
    posted = read_posted(posted_path(scratch, key))
    todo = plan(review, posted, diff_index(scratch, key))
    for line in describe(review, ctx, head, posted, todo):
        print(line)
    if dry:
        print("dry run: nothing was posted")
        return 0
    first = posted is None
    state = posted or {"reviewId": None, "tip": head, "comments": {}}
    path = posted_path(scratch, key)
    if not first:
        for item in todo["edit"]:
            old = state["comments"][item["noteId"]]
            if not int_ok(old.get("id")):
                raise Refused(f"{path.name}: the comment id of note {item['noteId']} is not a number")
            gh(["api", "--method", "PATCH", f"repos/{repo}/pulls/comments/{old['id']}", "--input", "-"], {"body": item["body"]})
            state["comments"][item["noteId"]] = {**old, "bodyHash": body_hash(item["body"])}
            write_posted(path, state)
            print(f"edited {location(item)}")
    text = review["body"].strip()
    changed = first or body_hash(text) != state.get("bodyHash")
    body = text if changed else ""
    if todo["body"]:
        body = (body + "\n\n" if body else "") + body_section(todo["body"])
    if not first and not todo["new"] and not todo["body"]:
        print("nothing new to post" + ("" if not todo["edit"] else "; the changed comments were edited"))
        return 0
    if first and not body and not todo["new"] and review["event"] != "APPROVE":
        raise Refused("nothing to post: the review has no body and no comments")
    if not body and review["event"] != "APPROVE":
        body = FOLLOW_UP
    payload = {"commit_id": head, "event": review["event"], "body": body, "comments": [api_comment(item) for item in todo["new"]]}
    response = gh(["api", "--method", "POST", f"repos/{repo}/pulls/{ctx['number']}/reviews", "--input", "-"], payload)
    review_id = response.get("id") if isinstance(response, dict) else None
    if review_id is None:
        raise Refused("GitHub did not return the id of the review; check the pull request before posting again")
    ids = comment_ids(repo, ctx["number"], review_id, todo["new"])
    state.update({"reviewId": review_id, "tip": head, "bodyHash": body_hash(text)})
    for item in todo["new"]:
        state["comments"][item["noteId"]] = {"id": ids.get(item["noteId"]), "bodyHash": body_hash(item["body"])}
    for item in todo["body"]:
        state["comments"][item["noteId"]] = {"id": None, "bodyHash": body_hash(item["body"])}
    write_posted(path, state)
    print(f"posted review {review_id} ({review['event']}, {len(todo['new'])} line comments, {len(todo['body'])} in the body) to {repo}#{ctx['number']}; recorded in {path.name}")
    return 0


def comment_ids(repo: str, number: int, review_id: object, sent: list[dict]) -> dict[str, int | None]:
    """{noteId: comment id} for the comments just posted: the review's comments are matched by path, line, and text, in order."""
    found: list[dict] = []
    for page in range(1, 11):
        chunk = gh(["api", f"repos/{repo}/pulls/{number}/reviews/{review_id}/comments?per_page=100&page={page}"])
        if not isinstance(chunk, list):
            break
        found += [c for c in chunk if isinstance(c, dict)]
        if len(chunk) < 100:
            break
    out: dict[str, int | None] = {}
    for item in sent:
        hit = next((c for c in found if c.get("path") == item["path"] and c.get("body") == item["body"] and int_ok(c.get("id"))
                    and c.get("line", c.get("original_line")) == item["line"]), None)
        out[item["noteId"]] = hit["id"] if hit else None
        if hit:
            found.remove(hit)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Post a review made on a review map to GitHub (dry run first; the user confirms).")
    parser.add_argument("--scratch", type=Path, required=True, help="the scratch directory with review-map.json")
    parser.add_argument("--review", type=Path, required=True, help="the JSON copied with \"Copy for GitHub\", e.g. $SCRATCH/review-KEY.json")
    parser.add_argument("--dry-run", action="store_true", help="print what would be posted and post nothing (always do this first)")
    args = parser.parse_args()
    if not args.scratch.is_dir():
        print(f"error: --scratch {str(args.scratch)!r} is not a directory", file=sys.stderr)
        return 2
    try:
        return run(args.scratch.resolve(), args.review, args.dry_run)
    except Refused as error:
        print(f"error: not posted: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
