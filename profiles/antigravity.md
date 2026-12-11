# Antigravity profile orchestration

- The primary agent is the orchestrator (Gemini 4 flagship model selected in Antigravity or T3 Code).
- All Gemini models in this profile are natively multimodal; use native vision for image and screenshot inspection.
- Preserve the primary model's context for authority, decomposition, decisions, approval gates, and synthesis.
- Generated subagent definitions live inside the `agent-orchestration` Antigravity plugin (`~/.gemini/config/plugins/agent-orchestration/`) with `subagent: true`, `mainAgent: false`, explicit native tool lists, and per-role `model` tiers (`flash` / `pro`).
- Routine execution and verification roles (`worker`, `validator`, `explorer`) route to `flash`; deep-reasoning roles (`worker-complex`, `debugger`, `planner`, `reviewer`, `design-partner`, `ux-critic`) route to `pro`.
- Structurally read-only roles with `bash = "deny"` (`planner`, `design-partner`, `ux-critic`) omit `run_command` and `manage_task`.
- When invoking `validator` on PR commits or checks that switch git refs, pass `Workspace: "share"` or `Workspace: "branch"` so it runs in an isolated worktree.
