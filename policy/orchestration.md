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
- Use `explorer` to search and read code, and `debugger` to find a root cause when no fix is wanted.
- Full gates are the project's complete documented checks: the full test suite, lint, typecheck, and build. An implementer runs only targeted checks (the affected tests, the package typecheck), so its brief names them and says that the full gates are `validator`'s.
- Run `validator` for the full gates once per round, on a deliverable (a PR, or a batch that lands together), whoever made the change. Its brief names the full gates when they are known.
- When `validator` reports a failure, continue the same implementer with the report. If the harness cannot continue it, start a new run of the same role with the original brief, the current diff, and the report; it counts as the next round.
- The first implementation and its validation are round 1; a fix and its re-validation are round 2. If `validator` still reports a failure in round 2, stop and ask the user. Never switch the implementer to another role without asking.
- The user controls which models run. By default, start subagents through the harness's native subagent tool, so each user-defined agent runs with the model and effort set in its definition, even when a host app's instructions recommend its own tools. Do not override an agent's model or effort.
- A host app such as T3 Code can run subagents on other harnesses and providers. Use its tools when the user turns on a preset with the `save-subscription` skill, or asks for another provider or model, a separate thread, or a child task in its own worktree.
- Ask each subagent for a short result: what it found or did, check results, and file paths with line numbers. No code dumps or logs.

## Specs and understanding

- The user makes the decisions about what a feature is. Before a feature or design is specified, ask for the user's own brief and do not propose a solution first. Use the `spec-brief` skill.
- Ask about gaps in the brief; offer options only when the user asks for them or the code limits the choice.
- Build against the frozen spec. A departure from it stops the work and goes to the user.
- Before the user signs a change off, check that they can explain it: `pr-review-map` asks 2–3 open questions, before the page for their own change and before the verdict for a colleague's. Skip it only when the user says so.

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
