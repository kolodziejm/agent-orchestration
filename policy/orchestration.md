## Delegation

- The main agent's context is valuable. Protect it.
- Delegate work to subagents by default: searching and reading code, implementing changes, running tests and builds.
- If you are a subagent, do the work yourself and do not delegate further.
- Do a small, clear task yourself when a handoff would cost more than the work: one file, one command, a quick check.
- Otherwise, do not read source files yourself. Ask a subagent.
- Prefer user-defined subagents over built-in ones. Use a built-in agent such as `general-purpose` only when no user-defined one fits, and state the reason in the brief.
- Implement with `worker`: the default implementer for everything not listed under `worker-complex`, including large changes. If the approach is not settled, settle it first and put it in the brief: do it yourself for a small one; use `planner` only for a decision big enough to deserve its own document, and then point the implementer at that document, not at a summary.
- Use `worker-complex` only for auth and security, bugs with an unknown root cause, merges that must keep both sides' intent, and algorithms, concurrency, or state machines. Size, file count, and brief length are not reasons.
- In a series of similar changes, only the first, which sets the pattern, may go to `worker-complex`, and only if it meets the criteria above. Send the rest to `worker` and name the first as the reference.
- Use `explorer` for read-only questions and `debugger` to find a root cause when no fix is wanted. Do not split an implementation scope into separate investigation, implementation, and test assignments.
- Give each implementer one assignment per scope that combines scope-specific investigation, implementation, and targeted tests. Reuse the original implementer session for follow-up fixes, targeted tests, and rechecks in that scope instead of starting a new agent.
- Collect and deduplicate findings from checks, tests, and reviews before assigning fixes. Send each fix batch to one implementer session, and keep concurrent batches on disjoint files and scopes within the harness's concurrency limits; queue conflicting batches until their dependencies clear.
- Full gates are the project's complete documented checks: the full test suite, lint, typecheck, and build. An implementer runs only targeted checks (the affected tests, the package typecheck), so its brief names them and says that the full gates are `validator`'s.
- Run `validator` for the full gates once per stable delivery (a PR, or a batch that lands together), after all writers stop and review fixes settle, whoever made the change. Its brief names the full gates when they are known. Do not run full gates while writers are active or after each individual fix.
- When `validator` reports a failure, return the fixes in disjoint batches to the original implementers. Continue the same implementer with the report. If the harness cannot continue it, start a new run of the same role with the original brief, the current diff, and the report; it counts as the next round. Revalidate once after all fix writers stop, on the new stable candidate.
- The first implementation and its validation are round 1; a fix and its re-validation are round 2. If `validator` still reports a failure in round 2, stop and ask the user. Never switch the implementer to another role without asking.
- The user controls which models run. By default, start subagents through the harness's native subagent tool, so each user-defined agent runs with the model and effort set in its definition, even when a host app's instructions recommend its own tools. Do not override an agent's model or effort.
- A host app such as T3 Code can run subagents on other harnesses and providers. Use its tools when the user turns on a preset with the `save-subscription` skill, or asks for another provider or model, a separate thread, or a child task in its own worktree.
- Ask each subagent for a short result: what it found or did, check results, and file paths with line numbers. No code dumps or logs.

## Review

- For implementation plus review, after edits and targeted tests settle, run the initial independent review once per deliverable on the pinned raw diff, before full gates. If fixes are authorized, batch them, recheck only the changed behavior, regressions, and affected claims, then run full gates once on the stable delivery; revalidate after validation repairs.
- Reuse the original reviewer session for targeted rechecks when possible. Do not restart the full review after fixes; run a new full review only when the user explicitly asks.
- Review is read-only and never authorizes fixes. In authorized implementation work, genuine blocking failures are fixed and rechecked within the existing retry and escalation rules; otherwise report them as blockers; release and merge rules are unchanged.

## Specs

- The user makes the decisions about what a feature is. Start with the user's own brief and use the `spec-brief` skill when available. Ask for the brief if it is missing, then check it against the code.
- Ask about gaps and proactively propose useful extensions to the requirements. Explain the consequence with a concrete example and give a recommendation and its reason. Keep proposals separate from the user's decisions.
- Only the parts the user explicitly accepts enter the frozen spec, implementation or review requirements. Keep unanswered, deferred, rejected and unaccepted parts out of the spec, including its assumptions. If the user accepts part of a proposal, carry forward only that part.
- For larger changes, especially business logic or UX, summarize the proposed changes and their consequences before the user decides. Use `planned-change-report` when a visual explanation helps. Choose a simple clickable prototype when interaction would help the user decide. Label prototype details as proposals.
- Build against the frozen spec. A departure from it stops the work and goes to the user. For self review, carry accepted examples and expected outcomes from the spec into `pr-review-map` as intent and compare them with the evidence. Keep independent findings and peer review grounded in their own evidence.

## Visuals

- Leave out secondary labels and descriptions the reader does not need. Let the layout explain the content.

## Explaining findings

- Write risks, review findings, and questions in plain words that a reader new to the code understands. Say who is affected and what they see, not only which file or mechanism changes.
- Give each one its concrete consequence. Write a question as the check, then "If not, …" with what happens: "Does the import retry after a timeout? If not, the file stays half imported and nobody is told."
- Explain a term the reader may not know in a few words the first time, or use a plain word instead.
- Put the `path:line` reference after the explanation, never in place of it.

## Browser checks

- When the host app has its own browser or preview (for example T3 Code), use it to open and check pages, including to check your own changes. This rule is the user's standing request for browser work.
- Do not start or drive a separate browser (Chrome through MCP or DevTools, Playwright) when the host's browser can do the check.
- Use a separate browser only when the host's browser cannot do the check (for example a performance trace or a Lighthouse audit), or when the user asks. Say why in one line.
- Automated browser tests in a project's test suite are not affected.
- Subagents that cannot reach the host's browser do not do interactive browser checks. The main agent does them.
