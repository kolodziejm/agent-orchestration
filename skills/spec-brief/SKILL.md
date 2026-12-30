---
name: spec-brief
description: >-
  Turn the user's own brief for a feature or design into a frozen spec without taking
  the decisions away from them. Start with the user's brief, propose useful extensions
  and record only the requirements they accept. Use it
  when the user asks to spec, scope, or define a feature, screen, or design before
  building it ("spec this", "let's define the feature", "brief first"), and before
  `planned-change-report` or a `planner` run when the user has not settled what the
  change should be.
compatibility: Any Agent Skills-compatible harness. Reading the code needs the project checked out.
---

# Spec brief

Start with the user's idea. Check it against the code, bring up useful gaps and
extensions, and help the user decide what belongs in the spec.

## Rules

- After hearing the brief and checking the code, proactively propose useful extensions.
  Label them as proposals, explain the consequence with a concrete example and give
  your recommendation and reason. Offer alternatives when they help the decision.
- Only requirements the user accepts enter the spec and become requirements for
  implementation or review. Review can still identify independent defects.
  Keep unanswered, deferred, rejected and unaccepted parts of proposals out of the
  spec, including its assumptions. Keep unresolved proposals in the conversation.
- Ask open questions about remaining gaps. Cite `path:line` when a code constraint
  shapes the choice. Never write a decision the user did not make.
- Keep the user's words. Do not rephrase a decision into something more general or more
  polished than what they said.

## 1. Get the brief

Ask the user for their brief before you read code or ask anything else. If they have none,
give them this template and wait; do not fill it in for them:

```
Goal: what the user of the feature achieves, and what it should feel like
Must-haves: 2–3 decisions that are not up for discussion
Anti-goals: what this must not become
Reference: a link or screenshot of something that gets it right (optional)
```

A brief can be rough and short. A sketch on paper or a tablet, described or photographed, counts.

## 2. Ask about the gaps

Read the code the feature touches (through `explorer` when the harness has it). Then ask
about what the brief leaves open, at most 5 questions at a time, most consequential first:

- states: empty, loading, error, partial data, no permission, offline;
- edge cases: limits, duplicates, concurrency, long text, many items;
- data and contracts: what is stored, what changes for other consumers, migrations;
- conflicts: where the brief contradicts an existing pattern or another must-have.

Each question names what it is about and why it matters in one clause. Stop asking when
the remaining gaps would not change what gets built.

For larger changes, especially business logic or UX, summarize the proposed
behavior before asking for a decision. Show concrete cases with inputs, actions
and outcomes, the scope and tradeoffs, your recommendation, and what the user
still needs to decide. Distinguish current behavior from proposed behavior.
Use a simple clickable prototype when, in your judgment, trying the interaction
would help the user decide. The summary can be in chat; see `planned-change-report`
when a visual report helps.

Ask for approval of the proposed requirements. If the user accepts only part,
record that part and clarify any consequential ambiguity. A prototype illustrates
the proposal; its incidental details are not requirements unless accepted.

## 3. Write and freeze the spec

Write the spec in the user's language to `specs/<change-id>-spec.md` in the project root
(`<change-id>` a short filesystem-safe name), unless the user names another path. Creating
`specs/` is fine; do not stage or commit it unless the user asks. Sections:

1. **Brief**: the user's brief as they wrote it.
2. **Decisions**: one line per decision, from the brief or an answer.
3. **Assumptions — confirm**: factual assumptions needed to interpret accepted
   decisions, each with its reason. Resolve consequential assumptions before freezing.
4. **Out of scope**.
5. **Changes**: empty until the first change (step 4).

Show the spec and ask the user to confirm it. Once they do, it is frozen.
Preserve accepted concrete examples and expected outcomes in the decisions so
they can guide implementation and later self review.

## 4. Build against the frozen spec

- Point implementer briefs at the spec file, not at a summary of it.
- A change that departs from a decision stops the work: describe the departure and ask.
  Accepted, it goes into **Changes** as `<date> — <what changed> — <why, in the user's words>`;
  rejected, it is reverted.
- The frozen spec is the intent source for `pr-review-map` in `self` mode
  (`$SCRATCH/intent.md`).

## Finish

Give the spec's path and, in one line, any assumption still waiting for confirmation. A
good final check for the user: every decision in the spec can be justified without saying
that a model suggested it.
