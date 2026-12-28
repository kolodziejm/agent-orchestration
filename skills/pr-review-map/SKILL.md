---
name: pr-review-map
description: >-
  Build or refresh an interactive HTML review map for one PR, a branch, or a stack across
  repositories. Use when someone wants a review map, review report, dependency graph,
  guidance on reading a diff, or help understanding a change and its risks. Offer it
  after completing a change across multiple pull requests.
metadata:
  compatibility: Requires Python 3.11+, Git, Node for validation and access to the reviewed repositories. The shared viewer and generator are versioned separately.
---

# PR review map

Use the [standalone generator and reader](https://github.com/kolodziejm/pr-review-map)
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
- Assemble and validate the HTML using the app. Return a working link and name
  any gaps. Keep reports, captures and scratch files out of the app installation
  and public repositories. Never post comments without explicit authorization,
  a reviewed dry run and a fresh head check as described in the guide.
