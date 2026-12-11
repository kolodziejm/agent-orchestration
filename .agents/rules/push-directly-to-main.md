---
trigger: always_on
---

In `/Users/marcin/code/agent-orchestration` the user allows pushing directly to `main` (said 2026-10-10: "w tym konkretnym repo możesz pushować bezpośrednio do maina").

**Why:** the user's own solo repo; a feature branch plus PR is unneeded ceremony here.

**How to apply:** commit on `main` and push to `origin/main` once the work is done and `scripts/check` passes; no branch or PR needed. Scope is this repo only — other repos keep the branch-first default.
