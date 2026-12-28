# Reader chapters

For new guided reports add `journey.v2.reader`. Existing manifests can omit it.
Write for a reader unfamiliar with the product. Begin each chapter with the product
model, the problem, and the change in short plain-English paragraphs. Define unfamiliar
terms before using them. Reuse the story's title, comparison rows and code anchors.
The chapter should explain the behavior before inviting a reader into the code.

Example for a single PR with one story and one illustrative case

```json
{
  "relations": [],
  "chapters": [{
    "story": 0, "pr": "A",
    "context": "Customers can schedule a weekly bill and choose when to see it.",
    "problem": "A ten-day warning cannot fit into a weekly schedule.",
    "change": "The editor shortens the warning when the schedule changes.",
    "exampleTitle": "A bill due January 15",
    "takeaway": "The warning moves to January 9 and the due date stays January 15.",
    "primary": 0, "steps": [0, 1]
  }]
}
```

- Chapters are in reading order and cover each story exactly once. `pr` must
  own a selected step. Across chapters, selected steps must cover every PR.
  `steps` are indices in that story's actual code steps. Choose a short,
  coherent sequence. Never add a step from an unrelated PR for coverage.
- `primary` is the zero-based case index within that story's filtered cases.
  Explain that case faithfully. Optional `headers` has three labels.
  `exampleIntro`, `problemTitle`, `changeTitle`, and `findingId` are optional.
  Link an existing review ID when a finding clarifies the case. Its `stories`
  must include this story, or, for an unscoped finding, its code anchor must
  belong to a PR in the selected steps. Optional `findingComparison` needs
  `findingId` and 2–4 rows of `{label, detail}` text, for example to compare
  conflicting dates. Optional
  `diagram` is a short list of flow labels. Optional `timeline` contains
  exactly two ranges with `label`, `start`, `end` and integer `span`
  in days from 1 to 36500.
- Always provide `relations`, using an empty list when there are none.
  A `dependency` runs from prerequisite to dependent and requires a matching
  code edge in the graph. A `feature` describes a shared outcome without
  implying a prerequisite. A `conflict` identifies incompatible behavior.
  Give each a specific grounded `reason`. Explain graph edges in relations.
  A mixed-PR story needs a declared relationship connecting its PRs.
  Independent PRs get separate stories. Put non-code deployment constraints
  in release rules where appropriate.
- Give findings a short `context` explaining the product situation before
  their risk and recommendation. Describe uncertainty and evidence honestly.
