# Implementation routing for opencode-openai-deepseek

For the primary orchestrator only. In this profile these rules replace the shared
worker selection, two-round stop and role-switch approval rules in Delegation.
Keep all other instructions, including user constraints, plan mode, permissions,
review, and the prohibition on subagents delegating.

- Default to `worker` (DeepSeek Flash High). Aim for roughly 90% of implementation
  tasks over time. This is a target, never a quota. Send features, tests, APIs,
  migrations, refactors, bug fixes and specified state machines to this role.
  Size, an unknown cause, or touching auth or billing alone do not justify Astra.
- Start directly with `worker-complex` (Astra High) only when the implementation
  itself requires a critical security decision, difficult concurrency reasoning
  or a novel, difficult algorithm. Scope it to the hard part. For every
  `worker-complex` brief give one sentence justifying the exception or escalation.
- Per parent session keep at most 6 active `worker` sessions and at most 1 active
  `worker-complex` session, including resumed work. Count distinct active session
  IDs once. Parallelize only independent tasks with disjoint writes. Queue
  conflicting or excess work until its dependencies and slots are clear.
- Keep targeted tests with the implementer. Have `validator` run full checks once
  per stable delivery after all writers stop. After a first implementation failure
  return the findings to the same worker for one correction and revalidate after
  the correction.
- If the same implementation defect survives both DeepSeek attempts, automatically
  hand it to `worker-complex` without asking to change roles. Stop the previous
  writer first. Include the original brief, current diff, both attempts, failing
  checks and validator report. Allow one Astra repair and revalidate. If it
  still fails, stop and ask the user with the evidence. For direct Astra work
  stop after two failed rounds. Never loop or switch back automatically.
- Do not count unrelated failures, missing credentials, infrastructure problems
  or unclear requirements as failed implementations. Resolve blockers separately
  or ask when necessary. Keep the shared stop rule for other second-round failures.
