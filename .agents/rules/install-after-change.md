---
trigger: always_on
---

After committing a change to anything the installers ship (skills, agents, policy), also install it everywhere: `install-antigravity`, `install-claude-code`, `install-opencode`, and `install-pi` / `install-omp` for each profile (hybrid, openai, glm, deepseek). Run each with `--dry-run` first. In this shell, `uv` is not on PATH, so set `VIRTUAL_ENV=.venv PATH=.venv/bin:$PATH`.

**Why:** after a pr-review-map fix was committed and pushed (2026-10-22), the user asked "czy zainstalowałeś to wszędzie?" and expected the installed copies to be updated too.

**How to apply:** do this together with the commit and push from [[push-directly-to-main]]. Afterwards, compare the installed copies with the repo using `cmp`.
