# Retired profiles

Historical adapters and evaluation fixtures only. The commands below refer to the old setup.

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

The optional `mistral-local` bundle runs all roles on Mistral 5 Nano. Register
the `omlx` provider separately before launching it. See
[local setup](pi-mistral-local.md). The Pi and OpenCode save-subscription
presets `pi-mistral-local` and `mistral-local` route only worker, validator and explorer.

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


### Legacy Pi runtime

The Pi launcher selects the profile's primary `--model` and `--thinking` and
exports `AGENT_ORCHESTRATION_PROFILE` before starting Pi. The settings are recorded in `_shared/control-plane.json`.
The operator owns settings, catalogs, auth, MCP and sessions. The adapters
never install, select, migrate, or validate framework packages.
