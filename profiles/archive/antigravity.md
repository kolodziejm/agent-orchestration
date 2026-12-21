# Antigravity profile orchestration

- The primary agent is the orchestrator (Gemini 4 Neon by default in T3 Code / Antigravity, or Carbon for heavy sessions).
- All Gemini models in this profile are natively multimodal; use native vision for image and screenshot inspection.
- Preserve the primary model's context for authority, decomposition, decisions, approval gates, and synthesis.
- Generated subagent definitions live inside the `agent-orchestration` Antigravity plugin (`~/.gemini/config/plugins/agent-orchestration/`) with `subagent: true`, `mainAgent: false`, explicit native tool lists, and per-role `model` tiers (`flash` / `inherit`).
- Routine execution and verification roles (`worker`, `validator`, `explorer`) route to `flash` (Gemini 4 Hydrogen); deep-reasoning roles (`worker-complex`, `debugger`, `planner`, `reviewer`, `design-partner`, `ux-critic`) use `inherit` so they match the session's selected primary model (Neon or Carbon).
- Structurally read-only roles with `bash = "deny"` (`planner`, `design-partner`, `ux-critic`) omit `run_command` and `manage_task`.
- When invoking `validator` on PR commits or checks that switch git refs, pass `Workspace: "share"` or `Workspace: "branch"` so it runs in an isolated worktree.
