# Prompt: build graphs.json (one subagent, after the change maps exist)

```text
Task: build the reading graph data for a review map. Do not edit, commit, check out,
stash, or push anything in the repositories; write only inside <scratch dir>.

Inputs:
- PRs in merge order, each KEY REPO RANGE NAME:
  <M /abs/monolith 1a2b3c4..feat/m "Monolith #123">
  <S /abs/repo main...feat/s "S #456">
- Change maps: <scratch dir>/pr-<key>.md (purpose, files by layer, flow, config,
  per-file notes).
- Schema and overlay format: <skill dir>/references/graph-schema.md
- Report language: <English by default; another language only when the user explicitly requests it>

Steps:
1. Run the scaffold:
   python3 <skill dir>/scripts/build_graph.py --out <scratch dir>/graphs.json \
     --pr <KEY REPO RANGE> --name <KEY NAME> [... one pair per PR] \
     [--title <KEY "PR title">] [--repo <KEY owner/name> when origin does not name it] \
     [--alias SPEC=PATH for workspace packages, SPEC=PATH@DIR for importers under DIR only] \
     [--groups <scratch dir>/groups.json] --overlay <scratch dir>/overlay.json \
     [--chunks <scratch dir>/chunks.json for a PR split into parts, in place of its --pr]
   Start with an empty overlay ({}). The script reads tsconfig/jsconfig "paths" and
   "baseUrl" nearest to each importer and follows re-exports through barrels (changed
   or not) to the files that define what an import takes itself; give --alias only for what those miss (workspace packages, resolved from
   package.json "exports"/"name" at the tip with `git show`, not by guessing), scoped
   with @DIR when two parts of the repo use the same prefix differently.
2. Read the printed summary and the generated graphs.json. For each PR check:
   - Every changed file is in exactly one node (groups list theirs in `files`).
   - Layers are right; fix wrong guesses with overlay `nodes.<ref>.layer`.
   - Edges the script cannot see are added in the overlay:
     PHP/Java DI and service definitions (`di`), routing config → controller
     (`route`), code → env/config/translations it reads (`config`), catalog →
     translations (`config`), a client calling a handler in another service or an
     earlier PR (`http`), a base class or router a changed file depends on as an
     unchanged reference node (`extraNodes` + `import`).
   - Tests point at their subject with kind `test` (the script also matches a test to one
     nearby file by its name's words; add the edge when it finds none or the wrong one).
   - For a PR split into parts, each part is a PR (`Ma`, `Mb`, …). Put what holds for a
     file in every part under the parent key (`M:path`), what holds in one part under
     the part key (`Mb:path`); see <skill dir>/references/chunks.md.
   - The summary names each PR's shared dependencies (`hub`). Keep a file there only
     when most of the PR uses it as a utility (i18n, error text, shared types); set
     `nodes.<ref>.hub` to false for a central file whose links carry the flow, or to
     true for a missed utility.
   - The summary says which mode each PR reads from (`readFrom`) and why; it follows
     from the graph, so fix wrong edges or layers rather than the mode.
3. Fill `role` for every node (one line, at most ~60 characters, report language)
   and `note` for files a reviewer could misread (one or two sentences, report
   language, may use <code>). Take them from the change maps; verify against the code.
   For a PR (or part) above 40 core files (the summary prints a hint), group the core
   files into 8-12 areas by feature or flow, taken from the change maps' layers and
   flow: overlay `clusters` ({"auth": {"label": "...", "order": 1}}, labels in the
   report language, order as the flow reads) and `nodes.<ref>.cluster` on each core
   file. Shared dependencies and tests need none; docs/config/i18n need none either, but
   a large set of them (translation catalogs) can get an area of its own (they still
   read last). For parts use the
   parent key, so an area spans the parts. A smaller PR may have areas too, when its
   files split into parts a reviewer takes differently.
   The summary's hint names the files a merge commit combined by hand (node `conflict`
   entries of kind `merged`, with the lines of each resolution) and counts those where a
   merge took one side's version (`picked`): look at each merged resolution (`git show
   --remerge-diff <sha> -- <path>`) against both sides and say in its `note` what it kept.
   Author one tour per distinct flow in the change maps' "Flows" section (at most 8, each
   of 3 to 15 steps): overlay `tours` ([{"id": "apple-web", "name": "...", "steps":
   [{"ref": "M:path", "side": "new", "lines": "12-30", "note": "..."}]}], name and notes
   in the report language, a note at most 80 characters, a parent key for parts). Check
   every step's lines with `git show <tip>:<path>` (`side: "old"` and the base for code
   the PR removes): they must show the code the note names. Leave `lines` out only when
   the whole file is the step.
   Add `summaries` ({"A": "..."}, a parent key for a split PR): per PR one or two short
   sentences in the report language saying what the PR does and what changes for users or
   the system, taken from the change map's Purpose and Changes. The merge-order header
   shows them; a PR without one just has no sentence.
   Attention: build_graph.py guesses each file's `attention` (mechanical, pattern, novel, risky; see
   <skill dir>/references/graph-schema.md, "Attention and size"). Take each change map's proposed class per file and set
   `nodes.<ref>.attention` where it differs from the guess (risky: auth, security gates, destructive or irreversible
   changes, contracts others depend on; mechanical: a rename or formatting sweep the guess missed), and for each risky or
   novel file the change map gives focus ranges for, `nodes.<ref>.focus` ([{"start": 12, "end": 30, "why": "...",
   "side": "new"}], lines at the tip, `side: "old"` for code the PR removes, `why` in the report language, one line, checked
   with `git show`). Leave `focus` out when the whole file matters. Add `"size"` at the top of the overlay only to override
   the computed tier (the summary prints it with the files and lines it counted).
4. Re-run build_graph.py with the overlay until the summary shows no missing roles,
   no core files without an area where you authored areas, every tour with its step
   count, the size tier and lines to read it prints, and no warnings you have not checked. If it reports an import cycle (type-only
   imports never make one), confirm it is real or drop the wrong edge with `dropEdges`.
5. Generate diffs and confirm every node has one:
   python3 <skill dir>/scripts/gen_diffs.py --graph <scratch dir>/graphs.json \
     --out <scratch dir>/diffs.json --pr <KEY REPO RANGE> [...] [--chunks <same file>] --strict
   Keep both outputs in <scratch dir>: the scripts record their arguments in
   <scratch dir>/review-map.json, which refresh.py replays when a branch moves.
   An overlay reference to a file the PR does not change is skipped with a
   warning; fix it rather than leave it. Then assemble a page and run validate.py: a tour
   step whose lines lie outside every hunk of its diff is a warning (the viewer opens the
   whole file); move it onto changed lines unless the unchanged code is the point.

Return only: the size tier with its lines to read, the files you marked risky or gave focus ranges, node and edge counts per PR, cross-PR edge count, the areas per PR with
their file counts, the tours with their step counts, the files resolved by
hand in merges with what each kept, the overlay path, and anything you could not
resolve (unmatched files, edges you were unsure about).
```
