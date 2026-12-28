---
name: pr-review-map
description: >-
  Open, create or refresh a local interactive review map for one PR, a branch, or a stack across
  repositories. Use when someone wants a review map, review report, dependency graph,
  guidance on reading a diff, or help understanding a change and its risks. Offer it
  after completing a change across multiple pull requests.
metadata:
  compatibility: Requires Python 3.11+ with SQLite, Git, loopback access and access to the reviewed repositories. Node is used for HTML validation.
---

# PR review map

Use the [local review app](https://github.com/kolodziejm/pr-review-map)
pinned by this skill. The agent supplies the analysis. Keep the review and its
source data in the user's environment.

## Locate the app

Resolve `SKILL_DIR` to the absolute directory containing this file. Keep the reviewed
repository as the working directory. Commands below work from any project.

```sh
LAUNCHER="$SKILL_DIR/scripts/map.py"
MAP="$(python3 "$LAUNCHER" root)"
```

If the pinned release is missing, install it once with
`python3 "$LAUNCHER" install`, then repeat the root command. This downloads
only the public tool from GitHub. All harnesses for this user share the release.
For an offline installation with a trusted clone containing the pinned revision,
use `python3 "$LAUNCHER" install --source /path/to/pr-review-map`.
If the app cannot be installed, explain what is missing. Do not fetch a different
version or recreate a substitute viewer.

Read `$MAP/GUIDE.md` before generating or refreshing a report. Resolve its references
and scripts relative to `$MAP`. Use `python3 "$LAUNCHER" doctor` to check prerequisites.
For every `pr-review-map` command in the guide, use `python3 "$LAUNCHER"` so all
harnesses use the pinned application.

## Open or resume

For an existing review use `python3 "$LAUNCHER" list --json` to find its ID,
then `python3 "$LAUNCHER" open ID --no-open`. To browse the library, omit the ID.
Return the printed loopback URL as a clickable link. The app starts the server
automatically and reuses it across harnesses. Leave it running for the user.
Omit `--no-open` when asked to launch the default browser. After a restart, run
the same open command to obtain a working link.

## Review workflow

- Pin the base and head for each PR. Use `self` for the user's changes or `review`
  for a peer review. Explain intent per PR, then show only evidenced connections.
  Keep unrelated changes separate. Default to English for the report.
- Follow the guide's workflow for graph, diffs, narrative and scenarios. For new
  guided reports read `$MAP/references/decision-guide.md`. Give each finding
  a concrete user goal, exact UI terms, sample inputs, actions and results.
  Separate how likely the situation is, what was checked, and the potential
  impact. Label simulations and untested assumptions explicitly.
- Keep verification prompts aligned with the actual steps and expected result.
  Preserve local suggestions, alternatives and private review state. Selecting
  Question or Suggested fix adds one editable item to My review. Copying a
  review or a verification prompt never authorizes publishing or running it.
- Prepare raw inputs in a private scratch directory outside public repositories
  and the app installation. Use `graphs.json`, `diffs.json`, `narrative.html`
  and the guided `scenarios.json`. Include context and evidence as described in
  the guide. Import the directory with the correct mode, for example

  ```sh
  python3 "$LAUNCHER" open "$SCRATCH" --mode self --no-open
  ```

- Check the import succeeded and return the printed review URL with any gaps.
  The local SQLite database stores inputs, comments, notes, decisions and
  progress on this computer. Identical inputs resume the same review. For a new
  head, refresh the sources and import again. Changed inputs produce a separate
  snapshot so earlier decisions remain available on the original review.
- Export a standalone HTML file only when requested. Use the review's **Export
  HTML** action or `python3 "$LAUNCHER" export ID --out "$OUT"` followed by
  `python3 "$LAUNCHER" validate "$OUT"`. This copy includes code and evidence
  and excludes local drafts. For selected comments use **My review**.
  Never post comments without explicit authorization, a reviewed dry run
  and a fresh head check as described in the guide.
