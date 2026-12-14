# Qwen local profile (Pi)

- DRAFT (2026-12-10), not yet evaluated. Every role points at Qwen4-35B-A3B (MLX 6-bit) served by LM Studio on this Mac at `http://127.0.0.1:1234/v1`, API identifier `qwen/qwen4-35b-a3b`.
- The `[route]` table makes this a `save-subscription` preset: `worker`, `validator`, and `explorer` go to the local model; `worker-complex`, `debugger`, `planner`, `design-partner`, `reviewer`, and `ux-critic` stay native.
- LM Studio must be running with the model loaded and the server started. It accepts 4 concurrent requests by default (Max Concurrent Predictions); further requests queue. Measured on the Mac Studio M5 Ultra 96 GB with 600-token replies: about 42 tokens per second per request, alone and with 3 requests in parallel.
- The model is loaded in LM Studio with a 65,536-token context (set 2026-12-10). The model supports up to 1,048,576 tokens.
- LM Studio's OpenAI-compatible API accepts `reasoning_effort` values `none`, `minimal`, `low`, `medium`, `high`, and `xhigh` for this model and rejects `off` (checked 2026-12-10). `supported_variants` lists the repository's five names to satisfy `tests/test_control_plane.py`; the roles use only `low` and `high`. Whether Pi sends the role variant as `reasoning_effort` is unverified, and `max` has no matching value.
- Pi needs an `lm-studio` provider with the model `qwen/qwen4-35b-a3b` in `~/.pi/agent/models.json`. This repository does not install that file.
- `harnesses/pi/generate.py` does not list this profile in `SUPPORTED_PROFILES`, so no Pi launcher or agent files are generated for it; it only feeds the `save-subscription` preset.
