# Understanding check

A change can pass every check and still be one the person signing it off cannot explain: the
owner of an agent-written change, or a reviewer who skimmed. Ask 2–3 open questions about the
change and check the answers against the code. The goal is to find what is not understood while it
is cheap to fix, not to grade anyone.

## When

- **`self`** (your own change): after the change maps (step 2) and before the user sees the
  narrative or the page, because the brief, risks, and notes would give the answers away.
- **`review`** (a colleague's change): after the user has read the page and before their verdict:
  when they say they are done, before you run `post_review.py --dry-run`, or when they ask to
  approve. A question before reading is pointless; this one checks what the reading left behind.
- Skip it when the user says so ("skip the check", "bez quizu") or asks for the map only; then say
  in one line that it was skipped. Ask once per run; on a re-review after a push, ask only about
  what changed since the last check.

## Questions

Draw them from the change maps' risks, contracts, failure paths, and the files marked `risky` or
`novel`, not from your own memory of the code: the maps were read fresh from the diff. Ask at most
3, the most consequential first, from these kinds:

- **Predict**: what happens with a given input or state ("a user without the role opens X", "the
  request is sent twice", "the list is empty").
- **Failure**: what the user sees, and what is logged, when a named dependency fails or times out.
- **Why**: why this approach over the obvious alternative, and what it costs. In `review`, ask what
  the author chose and what it costs, not whether it was right.
- **Contract**: who else depends on what changed, and what breaks for them if it ships first.

Rules:

- Open questions only, never multiple choice: the person has to produce the answer, not recognise it.
- A question must not contain its answer or point at the lines that hold it.
- Ask in the user's language, all questions in one message, and say they are answered from memory,
  without the diff or the page.
- Ask about behaviour and decisions, not trivia (names, line numbers, exact values).

## Checking the answers

For each answer, check it against the code at the tip and mark it:

- **Understood**: matches the code.
- **Partly**: right direction, a material part missing or wrong. Say which part, with `path:start-end`.
- **Gap**: does not match the code, or "I don't know". Give the right answer in two or three sentences
  with `path:start-end`, then ask the user to explain it back in their own words once.

Show the marks before you continue. Do not block the page or the review, and do not ask again in the
same run. Write the questions and marks to `$SCRATCH/understanding.md`.

## Where gaps go

- **`self`**: a gap the owner could not explain back goes into the brief, after the intent block, as
  `<section id="understanding" data-toc="Understanding">` with `<h3>Understanding gaps</h3>` and a
  `<ul class="gaps">`: one `<li>` per gap, the question in one line, then the `<code>path:start-end</code>`
  that answers it (`references/narrative.md`). Leave the section out when there is none. It does not
  count in the progress line; the owner decides whether a gap blocks the review.
- **`review`**: the page is already built, so gaps stay in the conversation. A gap is either the
  reviewer's or the code's. When the right answer needed more than the diff (an unstated assumption,
  a failure path with no test, behaviour that only a comment or the author could explain), draft one
  question for the author, with its `path:start-end`, and suggest the user add it as a Question note on
  those lines before "Copy for GitHub". Never add it to the review JSON yourself, and never post it.
  A reviewer whose answer was a Gap on a risk they marked OK should look at that risk again: say so,
  and leave the verdict to them.
