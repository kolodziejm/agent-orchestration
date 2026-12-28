# Finding guides and verification plans

For new guided reports in both self and peer review, add `reviewGuide` to each
review finding. Write for someone deciding what to say to the author. Use a
specific situation, a ready-to-send question, and an editable comment explaining
the impact and a supported fix. For a product decision, ask the owner to choose
when intent is unknown. Never imply that a product rule has been approved.

Give each alternative its own comment in the same order as `alternatives`.
Include short numbered verification steps, a visible expected result and a
status explaining what evidence exists and what remains unknown. Example fields
for a hypothetical finding with one alternative

```json
{
  "reviewGuide": {
    "question": "Can the January 10 override survive a switch to weekly dates?",
    "request": "The switch may omit the one-off date because three days already fit. Could we send the displayed deadline on every calendar switch?",
    "steps": ["Set January 10 for one occurrence.", "Switch to weekly dates, save and reopen."],
    "expected": "The occurrence is still due January 10.",
    "status": "The command was reviewed. A saved occurrence has not been checked.",
    "alternativeRequests": ["Could the server preserve the override instead? Please check both client and API conversions."]
  },
  "verificationPlan": {
    "surface": "Web and mobile",
    "setup": "Use a test task planned January 5 with a January 10 override.",
    "steps": ["Switch to weekly dates.", "Save and reopen in both clients."],
    "expected": "Both clients retain January 10.",
    "evidence": "The form code was inspected.",
    "limit": "No saved record was checked."
  }
}
```

Add an optional `reviewGuide.timeline` for two ranges sharing the same `end`.
Each row has `label`, `start`, `end`, and positive integer `span` in days
(up to 36500). Use concise date labels and accurate spans.

Add `verificationPlan` to each finding with an uncovered path and each
unverified `journey.v2.checks` entry. If a check and finding share the same
plan, set the check's `findingId` to the finding ID and put the plan on the
finding only. A simulated helper result can still leave the actual UI, save,
reload, or delivery untested. Describe the missing part and a safe, concrete
test using synthetic values in a local or sandbox environment. Separate
observations from expected results. Include relevant revision and evidence
limits. Never claim a test or approval occurred without evidence.

The reader moves from Overview through Understand, Findings and My review.
Choosing a question or suggested fix includes its editable comment immediately.
Save for later and Dismiss keep it out of the review. Private notes stay local
and are excluded from copied review text. My review groups comments by PR and
file and copies the complete draft on request. Verification prompts can be
copied for another agent, which should report the tested revision, actual
result and any blockers. Nothing is posted automatically. The full report
remains available for graph, diff and line-level work. On refresh, recheck
anchors, evidence and plans against the new revisions before carrying them
forward. Older manifests may omit these fields.
