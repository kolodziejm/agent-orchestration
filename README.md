# Agent Orchestration

Harness-agnostic source of truth for agent and subagent definitions, their
capability data, and the model/reasoning-effort routing used to generate
per-harness configuration.

This repository maintains no separate role prompts. A generated bundle contains agent or
subagent definitions, the model and effort values each harness needs to run them,
and, for every harness except DeepSeek Harness, one short orchestration policy for
the harness's global instruction file and the repository's Agent Skills:

```text
policy/routing.toml + policy/orchestration.md + profiles/*.toml + skills/
                  ↓
           harness generator
                  ↓
OpenCode / Codex / Claude Code
```

## Active profiles

| Profile | Primary | Delegation |
| --- | --- | --- |
| codex | Astra 6.3 High | Native Codex roles |
| claude | Opus High | Native Claude Code roles |
| opencode-openai-deepseek | Astra 6.3 High | Go Flash High for worker, explorer and validator |
| local | oMLX Nano Low | All nine roles on the local model |

Only top-level TOML files in `profiles/` are active. Historical adapters use
`profiles/archive/` for regression tests and old evaluations. Default builds
exclude those adapters. The bundle manifest records every managed role in the
internal orchestration bundle schema.

T3 uses the OpenCode instance IDs `opencode` and `local`. Run `./scripts/generate`
and point each instance's `OPENCODE_CONFIG` at the absolute path of its generated
`build/opencode/profiles/<profile>/t3.json`. If T3 already uses a separate copy,
back it up and replace it with the generated file after changing profiles.
To convert a merged profile, run
`python3 harnesses/opencode/t3_config.py path/to/profile/opencode.json`.

Only `opencode-openai-deepseek` uses the delegation policy in
`profiles/opencode-openai-deepseek.md`. Install its generated `delegation.md`
next to the profile's `opencode.json` in
`~/.config/opencode/profiles/opencode-openai-deepseek/` before using the generated
`t3.json`. The OpenCode installer registers the policy in an existing profile's
`opencode.json`. For a custom target, convert that installed config as above.
The orchestrator defaults to DeepSeek, with up to six independent workers and
one complex worker per parent session. Assignments combine each scope's
investigation, implementation and targeted tests. Independent review runs once
per deliverable on the pinned raw diff before full gates; targeted rechecks
follow fixes, and full gates run once per stable delivery. Escalate the same
defect after two DeepSeek attempts for one Astra repair. These are instructions,
not scheduler limits. Routing, permissions and model assignments stay unchanged.

The local override targets oMLX at `http://127.0.0.1:8000/v1`. Store the key
in `~/.local/state/agent-orchestration/omlx-key` with mode 0600. The generator
emits only a file reference. OpenCode reads the key at runtime.
Select the primary model and effort in the T3 thread picker.
The optional presets `deepseek-go` and `local` delegate only worker, explorer
and validator. Use them only when the host reports cross-provider support.

## Sources of truth

- `policy/routing.toml` — the canonical roles and their capability data
  (`description`, `mode`, `edit`, `bash`). It contains no model identifiers and no
  delegation graph between roles.
- `policy/orchestration.md` — the short orchestration policy for the primary agent
  and the only source of that text. Generators copy it unchanged between the
  `<!-- agent-orchestration:start -->` and `<!-- agent-orchestration:end -->` markers;
  installers merge that managed section into the harness's global instruction file.
- `skills/<name>/` — the Agent Skills packages and the only source of their
  content: a `SKILL.md` plus any supporting files (scripts, references, assets) at
  any depth below it. Generators discover every `skills/<name>/` directory and copy
  each of its files byte-for-byte; installers install each one as a managed file.
  Hidden entries and `__pycache__` directories are ignored. The skill name must be
  lowercase letters, digits, and single hyphens, every other path component must
  start with a letter or digit and use only letters, digits, `.`, `_`, and `-`, every
  file must be UTF-8 text, and no file below the skill's own `SKILL.md` may be named
  `SKILL.md`; generation fails rather than leave a file out.
- `profiles/*.toml` — the versioned model and reasoning-effort mapping for one
  execution profile. Each profile declares one `[models.<role>]` entry per role and
  a `[control_plane]` intent for the primary model, the small model, and the
  built-in `build`/`plan` mappings.
- `profiles/*.md` — profile addenda. The `addendum` key names the file and
  `harnesses/validate.py` requires it to exist. Only the OpenCode hybrid profile
  includes its addendum in generated output. Other addenda remain manual.
- `schema/*.json` — Draft 2020-12 schemas for routing documents, profiles, and
  evaluations, executed before the semantic checks.
- `harnesses/validate.py` — validates routing, every versioned profile, the profile
  addenda, and the evaluation documents without provider calls.

Model identifiers live only in `profiles/*.toml`; the generators read
`policy/routing.toml` for role capability data and validate each profile before
writing output.

## Decisions before implementation

Start with the user's brief. `spec-brief` can proactively suggest extensions
with a concrete example and a recommendation. Only explicitly accepted parts
enter the spec, implementation or self review. For larger business or UX
changes, summarize consequences before the decision. A simple clickable
prototype can help when interaction makes the choice clearer.
`planned-change-report` can visualize the proposal and `pr-review-map` can
compare accepted examples with observed evidence during self review.

Codex, Claude Code, OpenCode, Pi, OMP and Antigravity bundles carry these
skills and the shared policy. DeepSeek Harness currently ships a preset only,
without skills or a global instruction artifact. Its workspace instruction
plugin remains enabled with the existing byte budget. To use the guidance
there, provide the shared policy and relevant skill instructions in your
workspace's `AGENTS.md`. The DSH installer preserves user-owned content there
and does not install these instructions automatically.

## Generated output

`./scripts/generate` writes every supported harness output into the untracked
`build/` tree (`build/` and `generated/` are ignored). Markdown agent bodies are
empty. Codex reuses each role's canonical description verbatim for the required
[`developer_instructions` field](https://learn.chatgpt.com/docs/agent-configuration/subagents#custom-agents).
The global instruction artifact is the marker-wrapped `policy/orchestration.md` in `CLAUDE.md`
for Claude Code and `AGENTS.md` for OpenCode, Codex, Pi, and OMP. The same five
bundles carry each repository skill unchanged below `skills/<name>/`: its `SKILL.md`
and every supporting file. A bundle manifest lists the skill names under `skills`
and each supporting file, relative to `skills/`, under `skill_files`; the OMP
manifest claims every skill file in `files` instead. The DeepSeek Harness bundle
carries no instruction artifact and no skills.

| Bundle | Contents |
| --- | --- |
| `build/opencode/` | `agents/<role>.md` (description, mode, permissions), `profiles/<profile>/agent-routing.json` (per-role model/variant), `profiles/<profile>/control-plane.json`, `AGENTS.md` policy section, `skills/<name>/`, `manifest.json` |
| `build/codex/` | `agents/<role>.toml` (`name`, `description`, `developer_instructions`, `model`, `model_reasoning_effort`, `sandbox_mode`), `control-plane.toml`, `AGENTS.md` policy section, `skills/<name>/` |
| `build/claude-code/` | `agents/<role>.md` with the profile model and effort baked into frontmatter, `_shared/control-plane.md` intent note, `CLAUDE.md` policy section, `skills/<name>/`, `manifest.json` |

Where a harness cannot
install the primary model, small model, or built-in `build`/`plan` mappings, the
bundle records those values as control-plane intent only.

A custom output root is accepted only when it is the repository `build/<harness>`
destination or a directory below the process temporary root; any other destination
is refused before any file is written.

## Generate and check

The project requires Python 3.11 or newer and pins PyYAML 6.0.2 and jsonschema
4.25.1 in `pyproject.toml`, `requirements-dev.txt`, and `uv.lock`.

```bash
./scripts/generate
uv run --locked ./scripts/check
```

`./scripts/check` runs `harnesses/validate.py`, the `tests/` unittest suite, then
generates each OpenCode, Codex and Claude Code output twice into separate temporary roots and diffs the results. It never
reads or updates a committed snapshot, so nondeterministic generation fails the
check. Where `uv` is unavailable, the documented local fallback is:

```bash
PYTHON=.venv/bin/python ./scripts/check
```

The [PR review map app](https://github.com/kolodziejm/pr-review-map) owns its
generator, reader, Python tests and browser checks. This repository tests the
skill launcher and delivery through the harness bundles, including offline
installation from a pinned Git checkout.

## PR review map on a new computer

Install your harness below and run the launcher from the installed skill, or
from this checkout.

```sh
python3 skills/pr-review-map/scripts/map.py install
python3 skills/pr-review-map/scripts/map.py doctor
python3 skills/pr-review-map/scripts/map.py open
```

The first command downloads the pinned public revision into a shared per-user
directory. Each release has its own directory. An existing installation can
be used offline. The [skill instructions](skills/pr-review-map/SKILL.md)
also cover installing from an existing clone. All skill-capable
harnesses on that machine use the same release. The app can also run separately
from a checkout via `bin/pr-review-map`.

Use the same skill revision on work and personal machines to get the same
viewer. Opening a review starts or reuses the local server. On each computer,
the app keeps review inputs, progress and drafts in a separate SQLite library
under `${XDG_DATA_HOME:-~/.local/share}/pr-review-map/library`. The library
is shared by the user's harnesses and stays on that computer. Set
`PR_REVIEW_MAP_HOME` to a private absolute directory for a separate library.
Export HTML on demand for an offline copy containing the reviewed code and
evidence. Local notes, comments and progress stay in the library.
For a new guided review, the agent checks each candidate before import and
records the outcome. To revisit an existing map, ask the agent to recheck the
findings and give it the local review URL or ID. The agent can prepare inputs
with `recheck ID --out NEW_DIRECTORY`, run the checks, and import the directory
with `open NEW_DIRECTORY --require-verification --no-open`. Combined
implementation and review jobs run the initial independent review on the pinned
raw diff before full gates, recheck only fixes, then full gates once on the
stable delivery and generate the final graph, diffs and map once after stable
validation with actual gate status; standalone maps stay read-only. Rechecks
cover every prior ID including exclusions, and reused evidence must be verified
on current pins and recorded in the existing method and evidence fields. Partial
rechecks refresh the requested scope; full rechecks refresh every candidate.
Opening a review by ID simply resumes it. Private notes and selected comments
stay in the original review.

When updating the app, pin the released commit and matching version in
`skills/pr-review-map/scripts/map.py`, run the checks, then reinstall the skill
and pinned app. Application updates leave the SQLite library in place.
Existing standalone HTML reports retain their embedded viewer and browser drafts.

## Installation

Installers merge generated artifacts into a harness configuration, record what they
own in a manifest, delete files a previous manifest claimed, and roll back on
failure. Except for the OMP installer, which rolls back in memory, keeps no backups,
and removes the retired `APPEND_SYSTEM.md` name unconditionally even with no prior
manifest, every installer backs up each changed or removed file under
`~/.local/state/agent-orchestration/backups/<timestamp>-<unique>/<harness>/`.
Operator-owned runtime state — settings, catalogs, auth, MCP configuration, themes,
provider state, sessions, and caches — keeps its bytes, and the installers
never install, select, migrate, or validate framework packages. A first
installation reports existing files at managed names as collisions; every
installer except OMP requires `--adopt` before taking them over, while OMP refuses
the collision.

The OpenCode, Claude Code, Pi, and OMP installers also keep the orchestration policy
in a managed section of the harness's global instruction file, between the
`<!-- agent-orchestration:start -->` and `<!-- agent-orchestration:end -->` markers.
That file stays operator-owned. A missing file is created with only the managed
section, an existing section is replaced in place, and a file without markers gets
the section appended after one blank line; bytes outside the markers are never
changed. The file is not a managed name: it is never deleted or claimed in a
manifest, and a pre-existing one is merged without `--adopt` and without an OMP
collision. The write appears in `--dry-run` output and follows the backup and
rollback behavior above, so OMP rolls it back in memory and keeps no backup. Two
cases are refused before any file changes: an instruction file that is a symlink,
like every other symlinked destination, and one whose markers are malformed
(anything but none, or exactly one start marker followed by one end marker).

The same four installers install each repository skill as
`<target>/skills/<name>/`, the directory the harness discovers Agent Skills in: its
`SKILL.md` and every supporting file. Unlike the instruction file, each skill file is
an ordinary managed file: the manifest claims it, a reinstall replaces it with the
repository bytes, a skill or supporting file a later version drops or renames is
deleted, and it follows the collision, `--adopt`, backup, rollback, and `--dry-run`
behavior above. On a target that already has a manifest
from before skills were managed, a hand-copied skill at a managed name is taken over
without `--adopt`, backed up first when its bytes differ, while OMP refuses it until
you remove the copy.

Only those claimed skill files are ever written or deleted. Other skills in the
same `skills/` directory, and any other file inside a managed skill's directory, are
never touched; a directory a removed skill file leaves empty is removed, from the
file's own directory up to `skills/<name>/`, and a directory that still holds other
files is kept. A `skills` directory or skill directory that is a symlink is refused before
any file changes. If you copied these skills by hand into a directory several
harnesses read, such as `~/.agents/skills`, delete those copies after installing so a
stale duplicate cannot shadow the installed one.

### OpenCode

```bash
./scripts/install-opencode --dry-run
./scripts/install-opencode
```

Merges each profile's `agent-routing.json` and `control-plane.json` into an
existing `<target>/profiles/<profile>/opencode.json` (default
`~/.config/opencode`), preserving unrelated configuration, copies
`agents/<role>.md` and every `skills/<name>/` file, and upserts the policy section into
`<target>/AGENTS.md`. On a target with no profile config it writes only
`agents/<role>.md`, the skills, the `AGENTS.md` policy section, and the manifest, so
the `check-runtime` step below then fails
with `OpenCode runtime config is missing` until that config exists. It also removes
the legacy instruction files an earlier version registered.

Compare an effective configuration to the selected profile without changing it:

```bash
uv run --locked ./scripts/check-runtime --profile opencode-openai-deepseek --target ~/.config/opencode
```

### Claude Code

```bash
./scripts/install-claude-code --dry-run
./scripts/install-claude-code
```

Copies `agents/<role>.md`, every `skills/<name>/` file, and the
`_shared/control-plane.md` note into `<target>/` (default `~/.claude`) and upserts
the policy section into `<target>/CLAUDE.md`. A
managed section an earlier version of this installer wrote there is replaced in
place, preserving operator-authored content outside the managed section.

### Codex and T3 Code (manual installation)

The generator defaults to `profiles/codex.toml`.

| Model | Reasoning effort | Assignments |
| --- | --- | --- |
| `gpt-6.3-astra` | `medium` | `reviewer` |
| `gpt-6.3-astra` | `high` | Primary session, build, plan, `worker-complex`, `debugger`, `planner` |
| `gpt-6-luna` | `high` | `worker`, `design-partner`, `ux-critic` |
| `gpt-6-luna` | `medium` | `explorer`, `validator` |

The generated `control-plane.toml` records the intended defaults for reference.
For the main session, set `model = "gpt-6.3-astra"` and
`model_reasoning_effort = "high"` at the top level of `~/.codex/config.toml`.
In T3 Code, select Codex with Astra 6.3 and high effort for the main thread.
Use Codex's native subagents to apply the per-role settings.

The generator leaves `~/.codex` untouched. To install just the nine agent
definitions, back up any customized role files first. The copy asks before
overwriting an existing definition.

```bash
tmp_root="$(mktemp -d)"
python3 harnesses/codex/generate.py --output "$tmp_root/codex"
mkdir -p ~/.codex/agents
cp -i "$tmp_root/codex/agents/"*.toml ~/.codex/agents/
```

To install the orchestration policy and skills as well, continue in the same shell.

```bash
[ -e ~/.codex/AGENTS.md ] || cp "$tmp_root/codex/AGENTS.md" ~/.codex/
mkdir -p ~/.codex/skills
cp -R "$tmp_root/codex/skills/." ~/.codex/skills/
```

The `AGENTS.md` line copies the generated policy section only when
`~/.codex/AGENTS.md` does not exist yet. If you already have one, paste the
generated section (the two marker lines and everything between them) into it
yourself, replacing any earlier section between the same markers. The last line
copies each skill directory, `SKILL.md` and supporting files, into
`~/.codex/skills/`, overwriting files of the same name and leaving every other skill
there alone.

**Manual cleanup when upgrading.** Review any roles, skills and supporting files
retired since your previous installation. Remove only obsolete files installed
from this repository. Preserve your custom agents, skills and instructions.

## Repository layout

- `harnesses/<harness>/generate.py` — renders one harness bundle from `policy/` and
  `profiles/`.
- `harnesses/<harness>/install.py` — optional installer for that bundle.
- `harnesses/common.py` — profile contract validation shared by the generators and
  the managed policy-section and skill helpers shared by the generators and
  installers, and `harnesses/validate.py` — the source-validation entrypoint run by
  `scripts/check`.
- `scripts/` — `generate`, `check`, `check-browser`, `check-runtime`, `usage-audit`, and the per-harness installers.
- `audit/` — `usage_audit.py`, run through `scripts/usage-audit`: reads the Claude Code
  transcripts on the machine and reports token usage and priced cost by agent type,
  the model each agent type ran on each day, spawns by `subagent_type`, and per
  subagent run (and per round, for a continued one) the files edited and the full-gate and targeted test commands run. It
  writes outside the repository, prices every call from a default per-model table that a user config file can override,
  and its `README.md` holds the verdict rubric for reviewing whether a
  `worker-complex` run needed it. Covered by `tests/test_usage_audit.py`. Transcripts
  hold prompts and paths, so its output is never committed.
- `skills/<name>/` — the Agent Skills packages this repository distributes.
  `planned-change-report` and `completed-change-report` render a visual HTML
  explanation of a change before and after it is made; a harness may invoke them
  itself or the user may request them. `promote-changes-to-prod` ships a reviewed
  pull request through `develop` and `master` to a Railway deployment and runs only
  when the user asks for it.
  `pr-review-map` connects the harness to the
  [standalone review app](https://github.com/kolodziejm/pr-review-map).
  It explains changes per PR, presents realistic examples and separates
  scenario frequency, evidence and impact. My review collects selected
  comments by PR and file for a single Markdown export. See
  [PR review map on a new computer](#pr-review-map-on-a-new-computer).
  All generators except DeepSeek Harness include this skill.
- `evaluations/` — versioned evaluation configuration validated by `validate.py`.

## Security

Do not commit credentials, environment files, session data, provider tokens, or
complete runtime configurations. Profile files contain model identifiers, effort values,
and capability flags, never credentials. Installers merge into local configuration
rather than copying secrets into this repository, and `scripts/check-runtime` is
read-only and reports only known model, effort, instruction, and managed-agent fields.
