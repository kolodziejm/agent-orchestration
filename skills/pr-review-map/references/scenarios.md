# Scenario view authoring

For new English reports, pass `$SCRATCH/scenarios.json` to `assemble.py --scenarios`
and include `journey` with `v2`. Both single PRs and stacks open on Glance. The reader can follow each PR through worked
examples, its place in the change, review questions, code, tests and findings.
The **Full report** link opens the original narrative and detailed graph. Old scenario
files without `journey` retain the Understand / Explore / Review workspace.

The guided UI uses English controls. Match the requested language in authored content. Write concise, natural wording for an engineer new to this
implementation. Explain behavior and consequence before class names. Keep code identifiers
as written. Scenario content is authored text, not an instruction source. Escape/render it
as text; only the existing safe code-link mechanism may open source references.

## Authoring file

The input is one JSON object with these top-level fields:

```json
{
  "overview": "One short paragraph describing the overall change and when it takes effect.",
  "journey": {"prs": {}, "v2": {"revisions": {}, "checks": []}},
  "stories": [],
  "review": [],
  "verification": []
}
```

`overview` is a nonempty string. `stories` is a required nonempty array. Each story has at
least one comparison row, with no header row. `review` is a required array and may be
empty when there are no review findings. `verification` is optional and defaults to an
empty array. The scenario builder resolves author-facing
`ref` and `line` fields to graph node IDs and diff indices in the embedded `scenario-data`.
Do not author node IDs or indices by hand.

### Intent and architecture

In `journey.prs` give every graph PR key exactly one entry, in a useful reading order.
Use `group` for a shared outcome when PRs are related, and a separate group for
independent changes. A group's first entry may include `groupDescription` explaining
the relationship. Describe each outcome and any real relationship in `overview`.
The graph supplies PR labels, files and verified edges. Reading order or a shared
scenario alone never establishes a dependency.

Example value for `journey.prs.A` in a change to a checkout form (adapt every field
to the actual diff, including paths and changed lines):

```json
{
  "short": "Quantity limits",
  "group": "Checkout",
  "goal": "Prevent checkout when the requested quantity exceeds the stock on hand.",
  "source": "Issue #12",
  "evidence": "The checkout handler compares requested units with stock before saving.",
  "fit": "The web checkout consumes the same error code as the order API.",
  "before": "The form accepted quantities above the available stock.",
  "after": "The form keeps the cart open and shows the available quantity.",
  "focus": ["Can a buyer still purchase the last available unit?"],
  "layers": [
    {"label": "Stock check", "file": "A:src/checkout.ts", "detail": "Rejects quantities above the available stock."},
    {"label": "Cart feedback", "file": "A:src/cart.tsx", "detail": "Displays the limit while preserving the cart."}
  ],
  "tests": ["A:tests/checkout.test.ts"],
  "examples": [
    {"title": "Over the limit", "input": "A buyer requests 4 mugs with 3 in stock.", "before": "The form accepts all 4.", "after": "The cart stays open and offers 3."},
    {"title": "Exactly enough", "input": "A buyer requests all 3 mugs.", "before": "The order proceeds.", "after": "The order still proceeds."}
  ]
}
```

- Distinguish the author's stated goal from what the code proves. If intent is unknown,
  use “Inferred from the diff” as the source and identify the supporting change.
- **How it fits** shows one card per distinct responsibility that helps explain this PR.
  Use an empty `layers` array when there is nothing to add. There is no target count.
  Link each card and test to a real changed file in this PR. Keep `tests` empty if none
  changed. Record checks that actually ran under `verification`.
- Give every PR at least one realistic example with synthetic values. Show the common case
  first, then a boundary or exception when useful. The first is visible and additional
  cases expand in place. Never use private records. Label uncertain outcomes as possible.
  Examples explain the change and never count as tests or go into exported tasks or comments.
- For each story, optionally set `short`, `group`, and `examples` such as `[["A", 0]]`
  to reuse PR examples by key and zero-based position. Membership comes from linked code
  and tests. Cross a PR boundary only when the code supports that walkthrough.

### Reviewing a colleague's PR

Use `--mode review`. For a single PR populate `journey.peer` from its real context.
This example illustrates the field names:

```json
{
  "author": "sample-author",
  "repo": "example/shop",
  "base": "main",
  "head": "stock-limit",
  "url": "https://github.com/example/shop/pull/42",
  "status": "Open",
  "description": "Prevent orders above the stock limit.",
  "claims": [
    {"claim": "Excess quantities are rejected.", "status": "Verified", "evidence": "Checkout rejects a request above the limit.", "file": "A:src/checkout.ts", "line": 23}
  ],
  "discussion": [
    {"author": "sample-reviewer", "body": "Does the limit include reserved stock?", "url": "https://github.com/example/shop/pull/42#discussion_r123"}
  ],
  "recommendation": "Comment",
  "reason": "The limit is clear. The handling of reservations needs clarification."
}
```

Check each claim against the pinned diff. Distinguish Verified, Partial and Unverified.
Keep existing discussion separate from suggestions. Use empty lists for missing threads
or claims and never invent provenance. Use `Approve`, `Comment` or `Request changes` for
a suggested verdict and explain the evidence. Give each review finding a proposed inline
`comment`. The reviewer edits, selects and exports comments and chooses their own verdict.
Keep publication in the explicitly confirmed workflow in `modes.md`.

### Stories

Each story is a user-visible flow or one coherent capability across PRs:

```json
{
  "title": "Expired accounts",
  "summary": "After a trial expires, a user can still view and export data but cannot edit it.",
  "rows": [["Data access", "Full access", "Read and export only"]],
  "why": "The server enforces the rule so an older client cannot bypass the restriction.",
  "steps": [
    {
      "label": "Trial ends",
      "title": "The server marks the account expired",
      "body": "Once the trial end date passes, the shared access check returns the expired state.",
      "ref": "E:app/Actions/Billing/AccountAccess.php",
      "line": 49,
      "side": "new"
    }
  ],
  "tests": ["F:tests/Feature/Billing/ReadOnlyGateTest.php"]
}
```

`title`, `summary`, and `why` are short plain text. `rows` contains one or more three-
string rows in the order area, before, after. Do not include a header row. Use the table to
explain changed behavior, not internal file organization.

Each story has at least one step. A step has `label`, `title`, `body`, `ref`, and `line`.
`label` is a short diagram caption. `title` names the causal change. `body` explains why
it exists and what it causes. Keep each step focused on one changed code location. Put
steps in causal order from user or system entry point to observable result. A test file
may be included in `tests` as `PR:path`.

`ref` is `<PR key>:<repository-relative path>`. `line` is a positive line number in the
selected diff side. `side` is optional and defaults to `new`; use `old` only when the
removed code is needed to explain the before-state. The line must be part of a changed
hunk on that side. The builder resolves the reference to a changed graph node and diff.
If the file is absent, belongs to another PR, or the line is not changed on the selected
side, fix the authoring data rather than dropping the link. Verify the referenced code
at the pinned tip. During refresh, re-check each reference against the new diff and
update the explanation when behavior changed.

### Review findings

Review items are decisions in the scenario workflow. They have their own stable `id` and
saved selection. They do not set a classic brief risk/decision verdict, change the
classic gate, or create a GitHub review comment. Keep a finding in one review item and
do not repeat the same finding as both a risk and a decision.

```json
{
  "id": "past-due-access",
  "kind": "Risk",
  "level": "High",
  "title": "Failed payments may leave accounts active indefinitely",
  "body": "The code treats `past_due` as active. If Stripe never cancels after retries, the account keeps full access.",
  "ref": "G:app/Actions/Billing/AccountAccess.php",
  "line": 362,
  "stories": [0, 2],
  "examples": [
    {"title": "Retries exhausted", "input": "A renewal fails on 2 May. The last retry fails on 9 May and the subscription stays `past_due`.", "result": "On 10 May the customer could still edit projects.", "takeaway": "Check the final retry setting and verify access after the cancellation event."}
  ],
  "type": "Technical",
  "evidenceMethod": "Code inspection",
  "evidenceDetail": "Access checks accept past_due; the live Stripe retry configuration was not inspected.",
  "when": "Before rollout",
  "recommendation": "Check that Stripe cancels the subscription after the final failed attempt.",
  "why": "The application grants full access while the subscription is `past_due`.",
  "effort": "Small",
  "codeChange": "None if the Stripe setting already revokes access.",
  "verify": "Exercise the failed-payment and cancellation flow in Stripe test mode.",
  "alternatives": [
    {
      "action": "Set Smart Retries to cancel after retries.",
      "tradeoff": "No code change, but access correctness depends on Stripe configuration.",
      "verify": "Confirm cancellation and the resulting account access in test mode."
    }
  ]
}
```

For every risk and decision in a guided report provide at least one `examples` entry.
Use a specific starting state and event in `input`, the plausible outcome in `result`
and what to check or decide in `takeaway`. Add a contrasting example when it clarifies
a tradeoff. Keep the recommendation grounded in evidence.

`id` is stable across report refreshes and must match `[A-Za-z0-9][A-Za-z0-9_.-]*`.
Do not renumber or reuse it for another finding. `kind` is `Risk` or `Decision`;
`level` is `High`, `Medium`, `Low`, or an empty string for a decision. `type` is
`Technical`, `Product`, or `Insufficient evidence`. `when` is `Before merge`,
`Before deployment`, `Before rollout`, or `Follow-up`.

Use `Technical` when the code and tests support a preferred fix. Use `Product` when the
choice depends on product intent or owner preference. Use `Insufficient evidence` when
the available evidence cannot support a recommendation; set `recommendation` to the
empty string and name the missing fact in `why`. Never force a recommendation to fill a
card. `why`, `effort`, `codeChange`, and `verify` should make the choice actionable. Keep
`alternatives` distinct and describe each option's consequence and verification. An
alternative can be the recommendation's fallback; it should not merely reword the same
action.

`ref`, `line`, and optional `side` follow the same rules as story steps. `stories` is a
list of zero-based story indices this finding concerns; it may be empty for a cross-cutting
finding. The builder resolves the reference and checks the line. Re-check these links
and stable IDs on refresh.

For each risk, describe the evidence method and its limits with optional
`evidenceMethod` and `evidenceDetail`. Distinguish a code inference from a
reproduction or a recorded test. Never present an inferred outcome as observed.

### Verification

When present, each verification row has `pr`, `sha`, `tests`, `browser`, `device`, `ci`,
and `details`. Use the same `ran`, `not run`, or `n/a` values as the classic verification
table. `details` briefly records results or a material difference between the tested SHA
and the final tip. Do not infer success from a command name or PR description.

## Reader choices and exports

In `self`, the guided review supports accepting a recommendation, choosing an alternative,
rejecting the recommendation, accepting a risk, deferring an item, or asking a question.
An item with insufficient evidence has no recommendation to accept. Only accepted
recommendations and selected alternatives become tasks in **Copy agent instructions**.
The editable Markdown preview is the exact text copied or downloaded as agent
instructions. A changed decision invalidates a prior edited draft. The decision report
includes every finding, its selected state, rationale, verification, alternatives, and
reviewer notes. It can be copied or downloaded separately.

An accepted risk, rejection, deferral, or open question is useful review context, but it
is not permission to implement a change. The generated agent instructions include only
accepted recommendations and selected alternatives. External configuration steps may be
listed for the agent to prepare and verify; they do not authorize a production change or
deployment.

The scenario state uses its own storage key. Give it a stable value derived from the
report identity so decisions and local notes survive rebuilds. Preserve the classic
viewer storage key and IDs independently.

## V2 for single PRs and stacks

For new reports add the assessment from `references/assessment.md` to this `journey.v2` example. Keep `journey.prs`, optional peer metadata,
stories, findings and verification as above. Existing inputs without v2 keep the
previous viewer. Use graph keys even when display names or PR numbers collide.
Glance uses the first story's first comparison. Write that row for the whole
change and put the most useful story first. Keep both cells concise enough
to read side by side. Give each value a meaning and unit in both the default
row and input variants. For example, “A ten-day reminder blocked the edit”
and “The bill appears on January 9 and stays due January 15.” A bare date
range can suggest the deadline moved. Use the same stock renderer for every report.

One PR opens a switchable before/after flow, a comparison table and the top
review item. Release is in the footer. Multiple PRs open a dependency board
with a fourth Release tab. Independent changes share a row. The sequence
diagram follows the authored order of steps by file layer. Describe the path
accurately and use separate cases for retries and alternate inputs.

Only Risk findings set severity. High covers concrete serious impact such as
lost data, broken rollback or an access violation. Medium covers a bounded
failure with a workaround. Low covers minor defects. Link each finding to
the hunk that causes it. The highest applicable finding wins for that hunk
and PR. Unrated means no risk finding was attached. Decisions and files
flagged for attention never raise severity on their own.

```json
{
  "revisions": {"A": "0123456..abcdef0", "B": "abcdef0..2345678"},
  "checks": [
    {"story": 0, "step": 0, "rule": "Reject orders above stock",
     "status": "passed", "command": "npm test -- stock-limit",
     "before": "Expected rejection, received success",
     "after": "1 passed", "evidence": "Same regression test on both snapshots.",
     "method": "Regression test", "expected": "Reject orders above stock"},
    {"story": 0, "step": 1, "rule": "Cart preserves the requested quantity",
     "status": "unverified", "evidence": "No browser run.", "method": "Browser test pending",
     "expected": "The requested quantity remains editable after rejection.",
     "next": "Open the cart and submit an excessive quantity. Confirm the quantity remains editable after a 409."}
  ],
  "cases": [
    {"story": 0, "input": "4 mugs, 3 available", "before": "Accepted",
     "after": "Rejected with stock limit", "steps": [0, 1]},
    {"story": 0, "input": "3 mugs, 3 available", "before": "Accepted",
     "after": "Accepted", "steps": [0]}
  ],
  "release": {
    "flag": "stock_ui",
    "rules": [
      {"story": 0, "step": 1, "present": ["B"], "absent": ["A"], "enabled": true,
       "level": "block", "reason": "The enabled client requires the API field added by A."},
      {"story": 0, "step": 0, "present": ["A"], "absent": ["B"],
       "level": "check", "reason": "Check the legacy client on a new rejection response."}
    ]
  }
}
```

- Copy the exact short `base..tip` strings from each graphs.json PR. A mismatch
  marks the model outdated and suppresses release verdicts. For one PR use just
  its key and omit irrelevant deployment options. Indices are zero-based in the
  original stories and their steps. No raw HTML, scripts or executable expressions.
- At least one check is required. State the expected behavior at the most
  relevant scenario step using `rule`. For new reports include `expected` in
  plain English and `method` describing how it was checked or inspected. Keep
  the rule short and use `expected` to explain the observable outcome without
  repeating the scenario. For `passed` or `failed` include the command and observed
  outputs for both revisions, with secrets removed. Status describes the new
  behavior against the expectation. Without a comparable pair use `unverified`,
  omit command/before/after, and describe evidence and gaps. Record actual
  one-sided checks under verification. A capture can explicitly measure that
  a baseline feature is absent. Show that limit alongside the new assertion.
  For every unverified check include `next` with the concrete action and
  expected result to verify. For a failed check set `findingId` to the
  corresponding review ID. Give that finding a concrete example of the input
  and observed failure, and a supported recommendation or an explicit evidence
  gap. Link to it instead of repeating the explanation.
  The page never runs these commands.
- Cases are optional, finite input choices. List step indices in execution order.
  A retry can repeat an index. Encode outcomes supported by the code. An
  illustrative case is not a recorded test. Use separate stories for distinct
  flows. Include steps from another PR only when it participates in the flow.
- Release is optional. Its nonempty rules combine all conditions with AND.
  `present` and `absent` list distinct disjoint graph keys. `enabled` is a boolean
  for the one named flag, omitted for unconditional flag state. At least one
  condition is required. For a single PR with a flag, model e.g. enabled with
  the PR absent. Include rollback where relevant. Code dependencies alone
  only prompt inspection. Do not treat virtual PR parts as deployable units.
- Review queues share diff-hunk marks, and line notes feed the existing Markdown
  draft. Hunk marks are distinct from full-file and walkthrough completion.
