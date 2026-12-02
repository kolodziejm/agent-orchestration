# pr-review-map modes — goal: one skill serves both your own PRs (self) and a colleague's PRs (review).

**Trigger:** the owner uses the skill for PRs they wrote (often with agents) and for colleagues' PRs. Today the page mixes both views: SKILL.md calls it "a comprehension aid for the reviewer", but "Decisions for you" and "Ready to merge" assume the reader owns the change, and the only inputs are local git.

**Non-goals:** no second skill; the graph, diffs, budget, notes, tours, parts, and refresh behave the same in both modes; no change to existing localStorage keys; a page or manifest without a mode renders as `self` (today's decision semantics: pick an option).

## Modes

| | `self` (your PR, before review) | `review` (a colleague's PR) |
| --- | --- | --- |
| Intent source | your plan, issue, or session | PR description, linked issue |
| Decisions | "Decisions for you": question, Recommended, options; verdict = one option or Question | "Author's choices": what the author chose, the alternatives, your view; verdict = Agree, Disagree, or Question |
| Gate (progress line) | "Ready for review" / "Not ready: …" | "Approve" / "Request changes: …" (any Needs fix, Not routine, or Disagree) / "Comment: …" (only Questions) |
| Copy button | "Copy fix brief" (for an agent) | "Copy review" (Markdown review: Request changes, Questions, Disagreements, notes) |
| Verification table | what you ran | CI checks (unit 4) |

**Detection (SKILL.md step 1):** with a PR number, compare `gh pr view <n> --json author -q .author.login` with `gh api user -q .login`; equal → `self`, different → `review`. A branch with no PR → `self`. Ask only when unclear (co-authored, `gh` unavailable). The user can say the mode, and `--mode` overrides.

## Units

**U1 — Mode flag, decision and gate wording:** completed; deps: none. Check: `tests.test_pr_review_map` and the browser suites verdicts, brief, overlay, refresh, security, mdnote, and report pass; the full `./scripts/check` is run separately. In `self` the gate now reads "Ready for review" (was "Ready to merge"); `review` marks the author's option with `data-chosen` on `p.rec`, stores `agree` / `disagree` / `question`, and `*Rv` strings replace their base key in `review`.
- `assemble.py --mode self|review` (default `self`), recorded in `review-map.json` (`manifest.py`) and replayed by `refresh.py` (a manifest without it → `self`). The page carries the mode in its embedded config so the viewer picks strings and verdict options.
- Viewer: decision-card verdicts and the progress-line gate per the table; the copy button label and Markdown per mode. Verdicts stay stored by id; a `review` decision stores `agree` / `disagree` / `question`.
- `strings.json`: new keys for both modes in `pl` and `en`.
- `references/narrative.md`: one short section per mode for decisions (heading, card content, `data-chosen` on the author's option in review mode if the viewer needs it) and the gate. `references/change-map-prompt.md`: in `review`, decisions are choices the author made (what, alternatives, evidence); in `self`, open decisions for the owner.
- `SKILL.md`: replace "a comprehension aid for the reviewer, not a summary for its author" with the two modes in one or two lines; detection in step 1; `--mode` in step 6. Stays under 250 lines.
- Tests in `tests/test_pr_review_map.py` and the browser suites for both modes and the no-mode fallback.

**U2 — PR intent and "Claimed vs verified":** not started; deps: U1. `review`: a script reads the PR description, linked issue, and title with `gh`; the brief gains "Claimed vs verified" (each claim of the description: verified, not found, or partly, with a code link). `self`: the change maps compare the diff with the plan, issue, or session the user points to: "Not asked for" (stray debug, unrelated edits, TODOs) and "Planned but missing".

**U3 — "Copy PR description" (self):** not started; deps: U1. A button that turns the brief into a reviewer guide: what changes, risks, decisions and why, what was never tested, where to start reading.

**U4 — CI, existing threads, posting (review):** not started; deps: U2. Verification table from `gh pr checks`; unresolved review threads shown on their lines in the diff viewer; on request, post notes and verdicts as one GitHub review with inline comments (event from the gate), after confirmation, updating the earlier review on a later run (reuse the `review-triage` approach); record the last reviewed SHA and lead a refresh with what changed since.

Each unit ends with `uv run --locked ./scripts/check` (fallback `PYTHON=.venv/bin/python ./scripts/check`), one `CHANGELOG.md` "## Unreleased" bullet, the pr-review-map paragraph in `README.md` updated, then every installer (claude-code, opencode, pi and omp × 4 profiles).
