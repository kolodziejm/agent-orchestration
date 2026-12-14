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
OpenCode / Codex / Claude Code / Antigravity / Pi / OMP / DeepSeek Harness
```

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
  `harnesses/validate.py` requires it to exist, but no generator copies it into
  generated output. The addenda are inert, hand-copy sources for an operator's own
  global instructions.
- `schema/*.json` — Draft 2020-12 schemas for routing documents, profiles, and
  evaluations, executed before the semantic checks.
- `harnesses/validate.py` — validates routing, every versioned profile, the profile
  addenda, and the evaluation documents without provider calls.

Model identifiers live only in `profiles/*.toml`; the generators read
`policy/routing.toml` for role capability data and validate each profile before
writing output.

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
| `build/antigravity/` | Antigravity plugin bundle: `plugin.json`, `agents/<role>.md` (`subagent: true`, `mainAgent: false`, native tool list, `flash`/`inherit` model tier), `_shared/control-plane.md` intent note, `rules/AGENTS.md` policy section, `skills/<name>/`, `manifest.json` |
| `build/pi/{hybrid,openai,deepseek,glm}/` | `agents/<role>.md`, `_shared/control-plane.json`, `pi-<profile>` launcher, `AGENTS.md` policy section, `skills/<name>/`, `manifest.json` |
| `build/omp/{hybrid,openai,deepseek,glm}/` | `agents/<role>.md`, `config.yml` `modelRoles`, `AGENTS.md` policy section (not a manifest `files` claim), `skills/<name>/` (each file a manifest `files` claim), `manifest.json` |
| `build/dsh/` | `patch/cordis.patch.yml` (one subagent lane per role carrying provider, model, and effort, with a tool filter for restricted roles), `_shared/control-plane.md`, `manifest.json` |

The Pi launcher selects the profile's primary `--model` and `--thinking` and
exports `AGENT_ORCHESTRATION_PROFILE` before starting Pi. Where a harness cannot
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
generates each OpenCode, Codex, Claude Code, four Pi, four OMP, and DeepSeek
Harness output twice into separate temporary roots and diffs the results. It never
reads or updates a committed snapshot, so nondeterministic generation fails the
check. Where `uv` is unavailable, the documented local fallback is:

```bash
PYTHON=.venv/bin/python ./scripts/check
```

It ends with `./scripts/check-browser`, about 530 headless-Chrome checks of the
`pr-review-map` viewer in `tests/pr_review_map_browser/`: one file per feature and
one shared harness, `lib.js`, which drives Chrome over the DevTools protocol with
Node's built-in WebSocket. `fixtures.py` builds every review page they open from
small synthetic git repositories through the skill's own scripts into a temporary
directory. Suites run in light and dark, at 1440 and 800 px where layout matters,
four at once (about 40 s, `--jobs N` to change), and print one line per suite plus
each failure; any failure exits non-zero. They need Node 22 or newer and Chrome or
Chromium (found on `PATH` or in the usual install location; `CHROME=/path/to/binary`
names another). Whatever is missing is skipped with the reason, and with nothing
left to run the command exits 0: without Node or Chrome everything skips, without
network access to cdnjs (the viewer loads highlight.js from it) the highlighting
suites skip and the rest run offline, and without micromark the CommonMark checks of
copied notes skip. `SKIP_BROWSER_CHECKS=1 ./scripts/check` leaves the browser checks
out.

```bash
(cd tests/pr_review_map_browser && npm ci)    # optional: the pinned micromark for the CommonMark checks
./scripts/check-browser                       # every suite
./scripts/check-browser --only hubs,refresh --verbose
./scripts/check-browser --shots /tmp/shots    # also write screenshots to look at
```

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
uv run --locked ./scripts/check-runtime --profile openai --target ~/.config/opencode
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

### Antigravity

```bash
./scripts/install-antigravity --dry-run
./scripts/install-antigravity
```

Installs the generated Antigravity plugin (`plugin.json`, `agents/<role>.md`,
every `skills/<name>/` file, and `_shared/control-plane.md`) into `<target>/`
(default `~/.gemini/config/plugins/agent-orchestration`) and upserts the policy
section into `<target>/rules/AGENTS.md`, preserving operator-authored content
outside the managed section.

### Pi

```bash
./scripts/install-pi --profile hybrid --dry-run
./scripts/install-pi --profile hybrid
```

The four profiles are `hybrid` (default), `openai`, `deepseek`, and `glm`. The
default target is `~/.pi/agent` for `hybrid` and `~/.pi/profiles/<profile>` for the
others; `--target` selects an isolated fixture and `--bin-dir` overrides the
launcher directory (default `~/.local/bin`). The bundle manifest records every
managed file, and the installer deletes files a previous manifest claimed. Skills
are installed below `skills/<name>/` in the target of each profile. The
policy section is upserted into `AGENTS.md` in the target, the directory the
launcher exports as `PI_CODING_AGENT_DIR`, and is not a manifest claim. The
manifest's `format_version: 1` names the internal orchestration bundle schema, not a Pi host
or runtime version. Install each profile, then exit the current Pi process and
start the matching launcher, because profile roots are selected only at process
startup:

```bash
pi-hybrid    # mixed OpenAI + DeepSeek routing at ~/.pi/agent
pi-openai    # OpenAI routing at ~/.pi/profiles/openai
pi-deepseek  # DeepSeek routing at ~/.pi/profiles/deepseek
pi-glm       # Z.AI GLM routing at ~/.pi/profiles/glm
```

### OMP

```bash
./scripts/install-omp --profile hybrid --dry-run
./scripts/install-omp --profile hybrid
```

Installs `config.yml`, `agents/<role>.md`, and every `skills/<name>/` file into
`~/.omp/profiles/<profile>/agent` (override with `--target`) and upserts the policy
section into `AGENTS.md` in the same directory. It has no adoption or
overwrite mode: a collision at a managed name, including an existing skill file with
the same name, is refused. An `APPEND_SYSTEM.md` at
that retired managed name is removed on every install, including a first install
where no prior manifest claims it, and OMP keeps no on-disk backups. Start OMP with
the matching `omp --profile <profile>`.

### DeepSeek Harness

```bash
./scripts/install-dsh --dry-run
./scripts/install-dsh
```

Manages `cordis.patch.yml`, `.agent-orchestration/`, and the manifest under
`$DSH_HOME` (default `~/.dsh`). Neither `AGENTS.md` nor any skill is generated or
installed; as legacy
cleanup, a managed section an earlier version wrote into `AGENTS.md` is stripped
while operator-authored content outside the managed section is preserved.
Generate a Windows bundle with `--shell pwsh`.

### Codex and T3 Code (manual installation)

The generator defaults to `profiles/codex.toml`. Pass `--profile openai` to
select the shared OpenAI profile used by other harnesses.

| Model | Reasoning effort | Assignments |
| --- | --- | --- |
| `gpt-6.3-astra` | `medium` | Primary session, build, `reviewer` |
| `gpt-6.3-astra` | `high` | plan, `worker-complex`, `debugger`, `planner` |
| `gpt-6-luna` | `high` | `worker`, `design-partner`, `ux-critic` |
| `gpt-6-luna` | `medium` | `explorer`, `validator` |

The generated `control-plane.toml` records the intended defaults for reference.
For the main session, set `model = "gpt-6.3-astra"` and
`model_reasoning_effort = "medium"` at the top level of `~/.codex/config.toml`.
In T3 Code, select Codex with Astra 6.3 and medium effort for the main thread.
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
  when the user asks for it. `pr-review-map` builds an interactive HTML review map
  for a change of any size, one pull request, a branch, or a stack of dependent ones,
  and starts with each PR's intent and how the changes fit together. New English
  reports with changed lines use `journey.prs` in `scenarios.json`. Concrete examples
  lead into scenarios, highlighted diffs, tests, and recommendations. Owners can
  export decisions and selected tasks. Reviewers can edit a local Markdown draft
  with selected comments and their verdict. **Full report** opens the detailed
  brief (what changes for users,
  one table of contract changes, the risks ranked across all PRs, what was never
  tested, the decisions), then, as the change grows, a reading budget (lines to read
  of those changed, a bar of must read / read / skim / skip, the files to read by PR)
  and a per-PR reading list of the changed files with their real dependencies drawn as
  arcs, each file classed by attention (a chip, mechanical rows dimmed, an "Only what
  to read" filter, focus line ranges), links across the stack, an optional map that
  above 40 core files opens on a zoomable overview of areas, and each file's
  neighbourhood and side-by-side diff beside it. A small change (one PR, at most 10
  files and 400 lines) gets the brief, the diffs, and an open step list, no map; a
  large one (over 60 files, 3000 lines, or 3 PRs) adds the budget. Also tours that walk
  each flow across tabs and parts, review notes on lines, files, or whole PRs that copy
  as Markdown for an agent (the report's `path:line` references open their lines and
  each decision becomes a note in one click), the files resolved by hand in merges
  marked, a full-window workspace, a generated merge order, diagrams when they matter,
  the changes per PR as short bullets, and what to check before merging. It has two
  modes (`--mode self|review`, default `self`): for your own change the decisions are
  yours to pick and the page ends in "Ready for review" with "Copy fix brief"; for a
  colleague's change they are the author's choices to agree or disagree with, and it
  ends in Approve, Comment, or Request changes with "Copy review". Each mode reads
  the change's own words: `pr_context.py` (read-only `gh`) fetches a colleague's PR
  title, description, and linked issues, and the brief lists their claims as
  verified, partly, or missing against the code; for your own change the brief lists
  what the plan or ask did not call for and what it called for that is missing. In
  `self`, "Copy PR description" turns the brief into a PR body (summary, contract
  changes, risks, decisions, what was not tested, where to start, verification). In
  `review`, `pr_context.py --pr N` also reads the head commit's CI checks and the review
  threads already on the PR, and `assemble.py --context KEY=PATH` turns them into a
  generated CI block (passed / failed / pending, the failing checks linked) and
  unresolved threads under their lines in the diff (resolved and outdated ones counted,
  not drawn); `refresh.py` fetches them again. "Copy for GitHub" copies the review as
  JSON (the event from the gate, the body, a comment per line note), and
  `post_review.py` posts it with `gh` only after a `--dry-run` the user has seen and
  confirmed, refuses when the PR head has moved, and on a later run edits changed
  comments and posts only new ones; after a posted review the next refresh says what
  changed since it and badges those files;
  `chunks.py` splits a pull request too large for one map into parts cut from its
  commits, shown as tabs grouped under it with each shared file's whole-PR diff a
  toggle away; `refresh.py` rebuilds it after the branches move, flagging changed
  files and moved or stale notes, keeping the parts, and moving tour steps with
  their code; it carries its viewer template, Python scripts, and subagent prompts
  as supporting files and is covered by `tests/test_pr_review_map.py` and the
  headless-Chrome checks in `tests/pr_review_map_browser/`. Every generator except DeepSeek Harness
  copies them into its bundle, the OpenCode, Claude Code, Pi, and OMP installers
  install them into the harness's skills directory, and Codex takes a manual copy.
- `evaluations/` — versioned evaluation configuration validated by `validate.py`.

## Security

Do not commit credentials, environment files, session data, provider tokens, or
complete runtime configurations. Profile files contain model identifiers, effort values,
and capability flags, never credentials. Installers merge into local configuration
rather than copying secrets into this repository, and `scripts/check-runtime` is
read-only and reports only known model, effort, instruction, and managed-agent fields.
