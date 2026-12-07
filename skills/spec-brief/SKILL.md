---
name: spec-brief
description: >-
  Turn the user's own brief for a feature or design into a frozen spec without taking
  the decisions away from them: the user writes the brief first, the agent only asks
  about the gaps it finds, and the spec is written from the user's answers. Use it
  when the user asks to spec, scope, or define a feature, screen, or design before
  building it ("spec this", "let's define the feature", "brief first"), and before
  `planned-change-report` or a `planner` run when the user has not settled what the
  change should be.
compatibility: Any Agent Skills-compatible harness. Reading the code needs the project checked out.
---

# Spec brief

An agent that proposes first anchors the user on its own idea, and over time the user's
own sense of what a feature should be gives way to what models suggest. This skill keeps
the decisions with the user: the user decides, the agent draws the decisions out, checks
them against the code, and later builds them.

## Rules

- Do not propose a design, layout, flow, or solution before the spec is frozen, unless the
  user explicitly asks for proposals. Then give three options that differ on purpose (not
  one, and not three variations of one), label them as proposals, and go back to asking.
- Open questions come first. Offer options only when the code limits the choice: name the
  constraint with `path:line`.
- Never write a decision the user did not make. Something you inferred goes into the spec
  marked `Assumption — confirm`, and stays marked until the user confirms or changes it.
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

## 3. Write and freeze the spec

Write the spec in the user's language to `specs/<change-id>-spec.md` in the project root
(`<change-id>` a short filesystem-safe name), unless the user names another path. Creating
`specs/` is fine; do not stage or commit it unless the user asks. Sections:

1. **Brief**: the user's brief as they wrote it.
2. **Decisions**: one line per decision, from the brief or an answer.
3. **Assumptions — confirm**: what you inferred, each with its reason.
4. **Out of scope**.
5. **Changes**: empty until the first change (step 4).

Show the spec and ask the user to confirm it. Once they do, it is frozen.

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
