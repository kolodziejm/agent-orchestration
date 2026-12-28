"""Build the synthetic review pages the pr-review-map browser checks open.

Every fixture comes from a small git repository written here with fixed authors and
dates, run through the skill's own scripts (build_graph.py, gen_diffs.py,
assemble.py, validate.py, refresh.py) exactly as the skill runs them, so the SHAs and
the pages are the same on every run and nothing outside the output directory is read
or written.

Usage:
  fixtures.py build OUT              all static fixtures, one directory each, under OUT
  fixtures.py demo-v1 DIR            the refresh demo at v1: DIR/repo and DIR/scratch/review.html
  fixtures.py demo-move DIR          move the demo branches the way a fix round does
  fixtures.py demo-rebuild DIR [OUT] rebuild the demo page by hand (no refresh.py) into OUT (default DIR/scratch)

`build` prints one JSON line naming each fixture page; the demo commands print the
tips they leave ({"A": sha, "B": sha}, short SHAs).
"""

from __future__ import annotations

import html
import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "pr-review-map" / "scripts"
ENV = {
    **os.environ,
    "PYTHONDONTWRITEBYTECODE": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
    "GIT_AUTHOR_DATE": "2026-10-01T10:00:00Z",
    "GIT_COMMITTER_DATE": "2026-10-01T10:00:00Z",
}
NARRATIVE = (
    '<header><h1>{title}</h1><p class="sub">Sample.</p></header>\n<!-- review-map:graph -->\n'
    '<section id="pr-x"><h2>Per PR</h2><p><button type="button" class="tag" data-gopen="{key}"></button></p></section>\n'
)


def run(*args: object, cwd: Path | None = None, env: dict | None = None) -> str:
    result = subprocess.run([str(a) for a in args], cwd=cwd, env=env or ENV, capture_output=True, text=True)
    if result.returncode:
        raise SystemExit(f"{' '.join(map(str, args))} failed:\n{result.stdout}{result.stderr}")
    return result.stdout


def script(name: str, *args: object, cwd: Path | None = None, env: dict | None = None) -> str:
    return run(sys.executable, SCRIPTS / name, *args, cwd=cwd, env=env)


def git(repo: Path, *args: object, env: dict | None = None) -> str:
    return run("git", "-C", repo, *args, env=env)


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def commit(repo: Path, files: dict[str, str], message: str) -> None:
    write(repo, files)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def new_repo(path: Path) -> Path:
    shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True)
    git(path, "init", "-q", "-b", "main")
    return path


def validate(page: Path, *, rejects: tuple[str, ...] = ()) -> None:
    """validate.py must pass `page`; with `rejects` it must instead fail with exactly those errors (a substring each, in order)."""
    result = subprocess.run([sys.executable, str(SCRIPTS / "validate.py"), str(page)], env=ENV, capture_output=True, text=True)
    out = result.stdout.strip().splitlines()
    if rejects:
        errors = [line for line in out if line.startswith("error:")]
        ok = result.returncode != 0 and len(errors) == len(rejects) and all(r in e for r, e in zip(rejects, errors))
    else:
        ok = result.returncode == 0 and bool(out) and "OK" in out[-1]
    if not ok:
        raise SystemExit(f"validate.py {page}:\n" + "\n".join(out) + result.stderr)


def page(
    d: Path, repo: Path, prs: list[tuple[str, str, str]], title: str, *, lang: str = "en", overlay: Path | None = None,
    extra: tuple = (), narrative: str | None = None, assemble_extra: tuple = (),
) -> Path:
    """graphs.json, diffs.json, narrative.html, and review.html in `d` for `prs` [(key, range, name)]."""
    graph, diffs, narr, out = d / "graphs.json", d / "diffs.json", d / "narrative.html", d / "review.html"
    args: list[object] = ["--out", graph]
    for key, rng, name in prs:
        args += ["--pr", key, repo, rng, "--name", key, name]
    if overlay:
        args += ["--overlay", overlay]
    script("build_graph.py", *args, *extra, "--no-manifest")
    args = ["--graph", graph, "--out", diffs]
    for key, rng, _ in prs:
        args += ["--pr", key, repo, rng]
    script("gen_diffs.py", *args, "--strict", "--no-manifest")
    narr.write_text(narrative or NARRATIVE.format(title=title, key=prs[-1][0]), encoding="utf-8")
    assemble(graph, diffs, narr, title, out, lang=lang, extra=assemble_extra)
    return out


def assemble(graph: Path, diffs: Path, narr: Path, title: str, out: Path, *, lang: str = "en", previous: Path | None = None,
             rejects: tuple[str, ...] = (), extra: tuple = ()) -> None:
    script("assemble.py", "--graph", graph, "--diffs", diffs, "--narrative", narr, "--title", title, "--lang", lang,
           "--target", "local", "--out", out, "--no-manifest", *(["--previous", previous] if previous else []), *extra)
    validate(out, rejects=rejects)


def merged_pages(d: Path, title: str, counts: tuple[int, ...], *, pl: tuple[int, ...] = ()) -> dict:
    """Pages of the report in `d` whose first PR has its first n nodes (stored order) combined by hand in a merge each,
    one per n in `counts` (noise<n>.html; with n in `pl` also noise<n>-pl.html): for the conflict marks' noise rule."""
    out = {}
    for count in counts:
        data = json.loads((d / "graphs.json").read_text(encoding="utf-8"))
        for i, node in enumerate(data["prs"][0]["nodes"][:count]):
            node["conflict"] = [{"sha": f"{0xc0ffee00 + i:08x}", "kind": "merged", "lines": 2 + i}]
        graph = d / f"graphs-noise{count}.json"
        graph.write_text(json.dumps(data), encoding="utf-8")
        for lang in ("en", "pl") if count in pl else ("en",):
            page_out = d / f"noise{count}{'' if lang == 'en' else '-' + lang}.html"
            assemble(graph, d / "diffs.json", d / "narrative.html", title, page_out, lang=lang)
            out[f"noise{count}{'' if lang == 'en' else '-' + lang}"] = str(page_out)
    return out


# ---------------------------------------------------------------------------------------------------------------------
# stack: three stacked PRs (A, B, C) with cross-PR links, overlay edges, tests, docs, config, and translations.


def stack(d: Path) -> dict:
    repo = new_repo(d / "repo")
    commit(repo, {"README.md": "# x\n", "src/legacy.ts": "export const legacy = 1;\n"}, "base")
    git(repo, "checkout", "-q", "-b", "feat/a")
    commit(repo, {
        "src/contracts/item.schema.ts": "export type Item = { id: number; name: string };\n",
        "src/domain/item.ts": "import type { Item } from '../contracts/item.schema';\nexport const make = (id: number): Item => ({ id, name: 'x' });\n",
        "src/logic/item.service.ts": "import { make } from '../domain/item';\nimport type { Item } from '../contracts/item.schema';\n"
                                     "export const list = (): Item[] => [make(1), make(2)];\n" + "".join(f"// line {i}\n" for i in range(30)),
        "src/logic/item.service.spec.ts": "import { list } from './item.service';\ntest('list', () => expect(list()).toHaveLength(2));\n",
        "docs/items.md": "# Items\n\nHow items work.\n",
    }, "A")
    git(repo, "checkout", "-q", "-b", "feat/b")
    commit(repo, {
        "src/rest/item.controller.ts": "import { list } from '../logic/item.service';\nimport type { Item } from '../contracts/item.schema';\n"
                                       "export const get = (): Item[] => list();\n",
        "src/rest/item.controller.spec.ts": "import { get } from './item.controller';\ntest('get', () => expect(get()).toBeTruthy());\n",
        "src/rest/routes.ts": "import { get } from './item.controller';\nexport const routes = { '/items': get };\n",
        "config/app.yaml": "items:\n  page: 20\n",
    }, "B")
    git(repo, "checkout", "-q", "-b", "feat/c")
    commit(repo, {
        "web/ui/ItemList.tsx": "import type { Item } from '../../src/contracts/item.schema';\nimport { useItems } from './useItems';\n"
                               "export const ItemList = () => useItems().map((i: Item) => i.name);\n",
        "web/ui/useItems.ts": "export const useItems = () => fetch('/items').then((r) => r.json());\n",
        "web/ui/ItemList.test.tsx": "import { ItemList } from './ItemList';\ntest('renders', () => expect(ItemList).toBeTruthy());\n",
        "web/locales/en.json": '{"items": "Items"}\n',
    }, "C")
    overlay = d / "overlay.json"
    overlay.write_text(json.dumps({
        "nodes": {"A:src/logic/item.service.ts": {"role": "Lists items", "note": "Builds two <code>Item</code>s."},
                  "B:src/rest/item.controller.ts": {"role": "GET /items"},
                  "C:web/ui/useItems.ts": {"role": "Fetches /items"}},
        "edges": [{"from": "C:web/ui/useItems.ts", "to": "B:src/rest/item.controller.ts", "kind": "http"},
                  {"from": "B:src/rest/item.controller.ts", "to": "B:config/app.yaml", "kind": "config"}],
    }), encoding="utf-8")
    prs = [("A", "main...feat/a", "A #101"), ("B", "feat/a...feat/b", "B #102"), ("C", "feat/b...feat/c", "C #103")]
    out = page(d, repo, prs, "Stack sample", overlay=overlay)
    # The same report rebuilt with PR A's node ids reversed (A1 <-> A5, A2 <-> A4): read marks must follow the files.
    graph = json.loads((d / "graphs.json").read_text(encoding="utf-8"))
    ids = [n["id"] for n in graph["prs"][0]["nodes"]]
    swap = dict(zip(ids, reversed(ids)))

    def rename(value: str) -> str:
        return swap.get(value, value)

    for pr in graph["prs"]:
        for node in pr["nodes"]:
            node["id"] = rename(node["id"])
        for edge in pr["edges"]:
            edge["from"], edge["to"] = rename(edge["from"]), rename(edge["to"])
    for edge in graph.get("crossEdges", []):
        edge["from"], edge["to"] = rename(edge["from"]), rename(edge["to"])
    diffs = json.loads((d / "diffs.json").read_text(encoding="utf-8"))
    (d / "graphs-renumbered.json").write_text(json.dumps(graph), encoding="utf-8")
    (d / "diffs-renumbered.json").write_text(json.dumps({rename(k): v for k, v in diffs.items()}), encoding="utf-8")
    renumbered = d / "review-renumbered.html"
    assemble(d / "graphs-renumbered.json", d / "diffs-renumbered.json", d / "narrative.html", "Stack sample", renumbered)
    return {"page": str(out), "renumbered": str(renumbered)}


# ---------------------------------------------------------------------------------------------------------------------
# big: one PR of 103 files across twelve features (lane thinning, grouping a long list).


def big(d: Path) -> dict:
    repo = new_repo(d / "repo")
    commit(repo, {"README.md": "# big\n"}, "base")
    git(repo, "checkout", "-q", "-b", "feat/big")
    rnd = random.Random(7)
    feats = ["billing", "booking", "catalog", "clinic", "doctor", "invoice", "patient", "payment", "price", "schedule", "slot", "visit"]
    files = {
        "src/shared/types.ts": "export type Id = string;\n",
        "src/shared/db.ts": "import type { Id } from './types';\nexport const db = { get: (id: Id) => id };\n",
        "src/shared/logger.ts": "export const log = (m: string) => m;\n",
        "src/shared/errors.ts": "import { log } from './logger';\nexport class AppError extends Error { constructor(m: string) { super(log(m)); } }\n",
    }
    ui = set(rnd.sample(feats, 8))
    for i, f in enumerate(feats):
        F = f.capitalize()
        files[f"src/contracts/{f}.schema.ts"] = f"import type {{ Id }} from '../shared/types';\nexport type {F} = {{ id: Id }};\n"
        files[f"src/domain/{f}.entity.ts"] = f"import type {{ {F} }} from '../contracts/{f}.schema';\nexport const {f}Entity = (x: {F}) => x;\n"
        files[f"src/infra/{f}.repository.ts"] = (f"import {{ db }} from '../shared/db';\nimport {{ {f}Entity }} from '../domain/{f}.entity';\n"
                                                 f"export const {f}Repo = {{ find: (id: string) => {f}Entity({{ id: db.get(id) }}) }};\n")
        extra = ""
        if i % 3 != 0:
            other = feats[rnd.randrange(len(feats))]
            if other != f:
                extra = f"import {{ {other}Service }} from './{other}.service';\n"
        if i % 4 == 1:
            extra += "import { AppError } from '../shared/errors';\n"
        files[f"src/logic/{f}.service.ts"] = (f"import {{ {f}Repo }} from '../infra/{f}.repository';\n{extra}"
                                              f"export const {f}Service = {{ get: (id: string) => {f}Repo.find(id) }};\n")
        files[f"src/rest/{f}.controller.ts"] = (f"import {{ {f}Service }} from '../logic/{f}.service';\n"
                                                f"import type {{ {F} }} from '../contracts/{f}.schema';\n"
                                                f"export const {f}Controller = (id: string): {F} => {f}Service.get(id);\n")
        files[f"src/logic/{f}.service.spec.ts"] = f"import {{ {f}Service }} from './{f}.service';\ntest('x', () => expect({f}Service).toBeTruthy());\n"
        files[f"src/rest/{f}.controller.spec.ts"] = (f"import {{ {f}Controller }} from './{f}.controller';\n"
                                                     f"test('x', () => expect({f}Controller).toBeTruthy());\n")
        if f in ui:
            files[f"web/{F}Panel.tsx"] = f"import type {{ {F} }} from '../src/contracts/{f}.schema';\nexport const {F}Panel = (x: {F}) => x.id;\n"
    files["src/app.ts"] = "".join(f"import {{ {f}Controller }} from './rest/{f}.controller';\n" for f in feats) + "export const app = 1;\n"
    files["src/routes.ts"] = "".join(f"import {{ {f}Controller }} from './rest/{f}.controller';\n" for f in feats[:6]) + "export const routes = 1;\n"
    files.update({
        "scripts/migrate.ts": "export const migrate = () => 1;\n", "tools/codegen.ts": "export const codegen = () => 1;\n",
        "docs/arch.md": "# arch\n", "docs/flows.md": "# flows\n", "package.json": '{"name": "big"}\n',
        "locales/en.json": '{"a": "b"}\n', "locales/pl.json": '{"a": "b"}\n',
    })
    commit(repo, files, "big")
    out = {"page": str(page(d, repo, [("P", "main...feat/big", "P #900")], "Big sample", extra=("--alias", "@big/=src/")))}
    # 26 of the 103 files combined by hand is above a quarter (the marks hide), 25 is not (they show).
    return {**out, **merged_pages(d, "Big sample", (26, 25), pl=(26,))}


# ---------------------------------------------------------------------------------------------------------------------
# hub: one Polish-language PR of about 45 files shaped around three shared dependencies (an i18n package's index, the
# app's error texts that wrap it, and a locale helper only those two use), with folders enough for "Group by folder",
# tests, config, docs, and three long translation catalogs in one node (the tallest diff, for the sticky list).

HUB_I18N = "@acme/i18n"


def _ts_module(imports: list[tuple[str, str]], body: list[str]) -> str:
    return "".join(f"import {{ {names} }} from '{source}';\n" for names, source in imports) + "\n" + "\n".join(body) + "\n"


def _catalog(lang: str) -> str:
    keys = [f"settings.{state}.{i}" for i in range(80) for state in ("on", "off")]
    return "{\n" + ",\n".join(f'  "{k}": "{lang}:{k}"' for k in keys) + "\n}\n"


def hub(d: Path) -> dict:
    repo = new_repo(d / "repo")
    commit(repo, {"README.md": "# acme\n", "package.json": '{"name": "acme", "private": true}\n',
                  "apps/mobile/src/app/App.tsx": "export const App = () => null;\n"}, "base")
    git(repo, "checkout", "-q", "-b", "feat/sign-in")
    i18n = HUB_I18N
    m = "apps/mobile/src"
    screens = ["Login", "Settings", "Profile", "Home", "Welcome"]
    files: dict[str, str] = {
        # The i18n package: the index (a hub) and its locale helper (only hubs use it, so it joins them).
        "packages/i18n/src/locale.ts": _ts_module([], [
            "export type Locale = 'pl' | 'en';", "export const FALLBACK: Locale = 'en';",
            "export function pickLocale(tags: readonly string[]): Locale {",
            "  for (const tag of tags) {", "    const base = tag.toLowerCase().split('-')[0];",
            "    if (base === 'pl' || base === 'en') return base;", "  }", "  return FALLBACK;", "}"]),
        "packages/i18n/src/index.ts": _ts_module([("pickLocale, type Locale", "./locale")], [
            "const catalogs: Record<Locale, Record<string, string>> = { pl: {}, en: {} };",
            "let current: Locale = pickLocale([]);",
            "export function setLocale(tags: readonly string[]): void {", "  current = pickLocale(tags);", "}",
            "export function t(key: string, params: Record<string, string> = {}): string {",
            "  const text = catalogs[current][key] ?? key;",
            "  return text.replace(/\\{(\\w+)\\}/g, (_, name: string) => params[name] ?? '');", "}"]),
        "packages/i18n/src/index.spec.ts": _ts_module([("t, setLocale", "./index")], [
            "test('falls back to the key', () => {", "  setLocale(['pl-PL']);", "  expect(t('missing')).toBe('missing');", "});"]),
        # Three catalogs, one node: the tallest diff of the PR (each file's diff scrolls inside 70vh), for the sticky list.
        **{f"packages/i18n/locales/{lang}.json": _catalog(lang) for lang in ("de", "en", "pl")},
        # The app's error texts (hub): wraps the i18n index for every screen and flow.
        f"{m}/i18n/error-text.ts": _ts_module([("t", i18n), ("pickLocale", "../../../../packages/i18n/src/locale")], [
            "export type Failure = 'network' | 'cancelled' | 'denied' | 'unknown';",
            "export function errorText(failure: Failure): string {",
            "  return t(`auth.${failure}`, { locale: pickLocale([]) });", "}"]),
        f"{m}/i18n/error-text.spec.ts": _ts_module([("errorText", "./error-text")], [
            "test('names the failure', () => {", "  expect(errorText('network')).toContain('network');", "});"]),
        # Sign-in flow.
        f"{m}/auth/token-store.ts": _ts_module([], [
            "const memory = new Map<string, string>();", "export function saveToken(token: string): void {",
            "  memory.set('token', token);", "}", "export function readToken(): string | undefined {", "  return memory.get('token');", "}"]),
        f"{m}/auth/token-store.spec.ts": _ts_module([("saveToken, readToken", "./token-store")], [
            "test('keeps the token', () => {", "  saveToken('x');", "  expect(readToken()).toBe('x');", "});"]),
        f"{m}/auth/oauth-session.ts": _ts_module([("t", i18n), ("errorText", "../i18n/error-text"), ("saveToken", "./token-store"),
                                                 ("request", "../../../../packages/api-client/src/http")], [
            "export type SessionResult = { ok: true } | { ok: false; message: string };",
            "export async function startSession(code: string): Promise<SessionResult> {",
            "  const res = await request('/oauth/token', { code });",
            "  if (!res.ok) return { ok: false, message: errorText('denied') };",
            "  saveToken(res.body.token);", "  return { ok: true };", "}",
            "export const sessionTitle = () => t('auth.title');"]),
        f"{m}/auth/oauth-session.spec.ts": _ts_module([("startSession", "./oauth-session")], [
            "test('rejects an empty code', async () => {", "  expect((await startSession('')).ok).toBe(false);", "});"]),
        f"{m}/auth/use-auth.spec.ts": _ts_module([("useAuth", "./use-auth")], [
            "test('starts signed out', () => {", "  expect(useAuth().signedIn).toBe(false);", "});"]),
        f"{m}/auth/use-auth.ts": _ts_module([("startSession", "./oauth-session"), ("readToken", "./token-store"),
                                            ("errorText", "../i18n/error-text"), ("t", i18n)], [
            "export function useAuth() {", "  return { signedIn: !!readToken(), signIn: startSession, retry: t('auth.retry'),",
            "    failed: errorText('unknown') };", "}"]),
        # Deep links back into the app.
        f"{m}/deep-links/parse-link.ts": _ts_module([("errorText", "../i18n/error-text"), ("t", i18n)], [
            "export type Link = { screen: string; code?: string } | { error: string };",
            "export function parseLink(url: string): Link {", "  const u = new URL(url);",
            "  if (u.pathname === '/oauth') return { screen: 'Login', code: u.searchParams.get('code') ?? undefined };",
            "  return { error: u.pathname ? errorText('unknown') : t('link.empty') };", "}"]),
        f"{m}/deep-links/parse-link.spec.ts": _ts_module([("parseLink", "./parse-link")], [
            "test('reads the code', () => {", "  expect(parseLink('acme://x/oauth?code=1')).toEqual({ screen: 'Login', code: '1' });", "});"]),
        f"{m}/deep-links/router.ts": _ts_module([("parseLink", "./parse-link"), ("startSession", "../auth/oauth-session"), ("t", i18n)], [
            "export async function route(url: string): Promise<string> {", "  const link = parseLink(url);",
            "  if ('error' in link) return link.error;", "  if (link.code) await startSession(link.code);",
            "  return t('link.opened', { screen: link.screen });", "}"]),
        f"{m}/deep-links/router.spec.ts": _ts_module([("route", "./router")], [
            "test('reports a broken link', async () => {", "  expect(await route('acme://x/')).toBeTruthy();", "});"]),
        # Shared components.
        f"{m}/components/Button.tsx": _ts_module([], [
            "export type ButtonProps = { label: string; onPress: () => void };",
            "export const Button = ({ label }: ButtonProps) => label;"]),
        f"{m}/components/Field.tsx": _ts_module([("t", i18n)], [
            "export const Field = ({ name }: { name: string }) => t(`field.${name}`);"]),
        f"{m}/components/Field.test.tsx": _ts_module([("Field", "./Field")], [
            "test('labels the field', () => {", "  expect(Field({ name: 'email' })).toBeTruthy();", "});"]),
        f"{m}/components/Toast.tsx": _ts_module([("errorText, type Failure", "../i18n/error-text")], [
            "export const Toast = ({ failure }: { failure: Failure }) => errorText(failure);"]),
        f"{m}/components/ErrorBanner.tsx": _ts_module([("errorText, type Failure", "../i18n/error-text"), ("Button", "./Button"), ("t", i18n)], [
            "export const ErrorBanner = ({ failure }: { failure: Failure }) => [errorText(failure), Button({ label: t('auth.retry'), onPress: () => {} })];"]),
        # Navigation and wiring.
        f"{m}/navigation/linking.ts": _ts_module([("route", "../deep-links/router")], [
            "export const linking = { prefixes: ['acme://'], subscribe: (url: string) => route(url) };"]),
        f"{m}/app/providers.tsx": _ts_module([("setLocale", i18n), ("linking", "../navigation/linking")], [
            "export const Providers = ({ children }: { children: unknown }) => {", "  setLocale(['pl-PL']);",
            "  return [linking, children];", "};"]),
        f"{m}/app/App.tsx": _ts_module([("Providers", "./providers"), ("Stack", "../navigation/stack")], [
            "export const App = () => Providers({ children: Stack() });"]),
        # Web bundle that shares the i18n package.
        "web/resources/js/flash.ts": _ts_module([("t", i18n), ("errorText", "../../../apps/mobile/src/i18n/error-text")], [
            "export function flash(kind: string): string {", "  return kind === 'error' ? errorText('unknown') : t(`flash.${kind}`);", "}"]),
        "web/resources/js/flash.spec.ts": _ts_module([("flash", "./flash")], [
            "test('error flash', () => {", "  expect(flash('error')).toBeTruthy();", "});"]),
        "web/resources/js/lang.ts": _ts_module([("setLocale", i18n), ("flash", "./flash")], [
            "export function boot(tags: readonly string[]): string {", "  setLocale(tags);", "  return flash('ready');", "}"]),
        # The API client the session uses.
        "packages/api-client/src/types.ts": _ts_module([], [
            "export type Response<T> = { ok: boolean; status: number; body: T };", "export type TokenBody = { token: string };"]),
        "packages/api-client/src/http.ts": _ts_module([("type Response", "./types"), ("t", "../../i18n/src/index")], [
            "export async function request(path: string, body: unknown): Promise<Response<any>> {",
            "  const res = await fetch(path, { method: 'POST', body: JSON.stringify(body) });",
            "  return { ok: res.ok, status: res.status, body: res.ok ? await res.json() : { message: t('http.failed') } };", "}"]),
        "packages/api-client/src/http.spec.ts": _ts_module([("request", "./http")], [
            "test('posts', async () => {", "  expect(request).toBeTruthy();", "});"]),
        # Config, lockfile, and docs.
        "apps/mobile/app.json": '{"expo": {"scheme": "acme", "name": "Acme"}}\n',
        "apps/mobile/eas.json": '{"build": {"preview": {"distribution": "internal"}}}\n',
        "apps/mobile/tsconfig.json": '{"compilerOptions": {"strict": true, "paths": {"@acme/i18n": ["../../packages/i18n/src/index.ts"]}}}\n',
        "apps/mobile/babel.config.js": "module.exports = { presets: ['babel-preset-expo'] };\n",
        "eslint.config.js": "export default [{ rules: { 'no-console': 'error' } }];\n",
        "pnpm-lock.yaml": "lockfileVersion: '9.0'\n",
        "package.json": '{"name": "acme", "private": true, "workspaces": ["apps/*", "packages/*"]}\n',
        "docs/architecture/sign-in.md": "# Sign-in\n\nThe OAuth session, deep links, and error texts.\n",
    }
    # Screens: each uses both i18n hubs and two components; Settings is long.
    for name in screens:
        body = [f"export const {name}Screen = () => [", f"  t('{name.lower()}.title'),", "  errorText('network'),",
                "  Button({ label: t('ok'), onPress: () => {} }),", "  Field({ name: 'email' }),", "];"]
        if name == "Settings":
            body += [f"export const setting{i} = (on: boolean): string => (on ? t('settings.on.{i}') : t('settings.off.{i}'));"
                     for i in range(220)]
        imports = [("t", i18n), ("errorText", "../i18n/error-text"), ("Button", "../components/Button"), ("Field", "../components/Field")]
        if name == "Login":
            imports.append(("useAuth", "../auth/use-auth"))
            body.append("export const login = () => useAuth().signIn('code');")
        files[f"{m}/screens/{name}Screen.tsx"] = _ts_module(imports, body)
    files[f"{m}/screens/LoginScreen.test.tsx"] = _ts_module([("LoginScreen", "./LoginScreen")], [
        "test('renders', () => {", "  expect(LoginScreen()).toHaveLength(4);", "});"])
    files[f"{m}/navigation/stack.tsx"] = _ts_module([(f"{n}Screen", f"../screens/{n}Screen") for n in screens], [
        "export const Stack = () => [" + ", ".join(f"{n}Screen" for n in screens) + "];"])
    commit(repo, files, "feat: sign in with OAuth")
    overlay = d / "overlay.json"
    overlay.write_text(json.dumps({
        "nodes": {
            f"M:{m}/auth/oauth-session.ts": {"role": "Exchanges the OAuth code for a token"},
            "M:packages/i18n/src/index.ts": {"role": "Translation lookup shared by the app and the web bundle"},
            f"M:{m}/i18n/error-text.ts": {"role": "Failure texts for every sign-in error"},
            f"M:{m}/app/App.tsx": {"layer": "wiring"}, f"M:{m}/app/providers.tsx": {"layer": "wiring"},
            f"M:{m}/navigation/linking.ts": {"layer": "wiring"},
            "M:packages/api-client/src/types.ts": {"layer": "contract"},
        },
        "edges": [
            {"from": f"M:{m}/navigation/linking.ts", "to": "M:apps/mobile/app.json", "kind": "config"},
            {"from": "M:packages/i18n/src/index.ts", "to": "M:apps/mobile/tsconfig.json", "kind": "config"},
            {"from": f"M:{m}/app/App.tsx", "to": "M:apps/mobile/babel.config.js", "kind": "config"},
        ],
    }), encoding="utf-8")
    out = page(d, repo, [("M", "main...feat/sign-in", "M #47")], "Hub sample", lang="pl", overlay=overlay,
               extra=("--alias", f"{i18n}=packages/i18n/src/index.ts"))
    return {"page": str(out)}


# ---------------------------------------------------------------------------------------------------------------------
# sfc: Vue, Svelte, and Astro files with hunks in each block, files whose language highlight.js loads on demand, and
# block comments over several lines (a new file's doc comment, a comment opened on one side only, a hunk that starts
# inside a doc comment, an HTML comment).


def sfc(d: Path) -> dict:
    repo = new_repo(d / "repo")
    tpl = (["<template>", '  <article class="visit-card" :class="{ active }">']
           + [f'    <p class="row-{i}">{{{{ visit.field{i} }}}}</p>' for i in range(14)]
           + ["    <button type=\"button\" @click=\"emit('open', visit.id)\">Open</button>", "  </article>", "</template>", ""])
    scr = (['<script setup lang="ts">', "import { computed } from 'vue';", "import type { Visit } from '../types';", "",
            "const props = defineProps<{ visit: Visit; active: boolean }>();",
            "const emit = defineEmits<{ (e: 'open', id: number): void }>();"]
           + [f"const value{i} = computed(() => props.visit.field{i} ?? 0);" for i in range(12)]
           + ["export function label(v: Visit): string {", "  return `${v.id}: ${v.name}`;", "}", "</script>", ""])
    sty = (['<style lang="scss" scoped>', "$gap: 8px;", ".visit-card {"]
           + [f"  .row-{i} {{ margin: $gap * {i}; color: #333; }}" for i in range(12)]
           + ["  &.active { border-color: var(--accent); }", "}", "</style>", ""])
    vue = "\n".join(tpl + scr + sty)
    svelte = "\n".join(['<script lang="ts">', "  import { onMount } from 'svelte';", "  export let count: number = 0;"]
                       + [f'  let item{i}: string = "v{i}";' for i in range(12)]
                       + ["  onMount(() => { count += 1; });", "</script>", "", "<main>"]
                       + [f"  <p>{{item{i}}}</p>" for i in range(10)]
                       + ["  <button on:click={() => count++}>{count}</button>", "</main>", "", '<style lang="scss">',
                          "  main { padding: 1rem; }", "  p { color: red; }", "</style>", ""])
    astro = "\n".join(["---", "import Layout from '../layouts/Layout.astro';", "const title: string = 'Visits';", "---",
                       "<Layout title={title}>", "  <h1>{title}</h1>", "</Layout>", "<style>", "  h1 { color: navy; }", "</style>", ""])
    doc = ["/**", " * The platforms the landing lists, in display order. Each status (and an",
           " * optional `url`) lives in `platforms.json`, which the server also reads to",
           " * declare only released platforms in the structured data",
           " * (`App\\Shared\\Presentation\\LandingPlatforms`). The label and the action of",
           " * each status come from `platformStatusCopy`, so the tile of a released",
           " * platform follows from `platforms.json`. Releasing a platform is not only",
           ' * that change: several landing messages state "coming soon" in words (see the',
           ' * "Platform launch checklist" in docs/domains/beta-and-public-surfaces.md).',
           " * Linux is deliberately not listed.", " */"]
    platforms = "\n".join(["import type { Platform } from './types';", ""] + doc
                          + ["export const landingPlatforms: readonly Platform[] = ['ios', 'android'];", "const glob = 'lib/*';",
                             "export const shown: number = 3;", "/* opens here", "   and closes */ export const tail = 2;", ""])
    legacy = (["export const a = 1;", "/* legacy:", "export const b = 2;", "*/", "export const c = 3;", "export const d = 4;",
               "export const e = 5;"] + [f"export const f{i} = {i};" for i in range(10)]
              + ["/**"] + [f" * Doc {w}" for w in ("one", "two", "three", "four", "five", "six, before", "seven", "eight")]
              + [" */", "export function keep(): number { return 1; }", ""])
    legacy2 = (["export const a = 1;", "export const b = 2;", "export const c = 3;", "/* disabled:", "export const d = 4;", "*/",
                "export const e = 5;"] + legacy[7:])
    legacy2[legacy2.index(" * Doc six, before")] = " * Doc six, after"
    landing = "\n".join(["<main>", "  <!-- hidden until launch:", '  <section class="beta">Beta</section>', "  -->",
                         '  <p class="live">Live</p>', "</main>", ""])
    commit(repo, {
        "web/src/components/VisitCard.vue": vue, "web/src/routes/+page.svelte": svelte,
        "Dockerfile": "FROM node:20-alpine\nWORKDIR /app\nCOPY . .\nRUN npm ci\n", "app/build.gradle": "plugins {\n  id 'java'\n}\n",
        "api/visit.proto": 'syntax = "proto3";\nmessage Visit {\n  int64 id = 1;\n}\n', "web/.env.development": "API_URL=http://localhost\n",
        "db/schema.pgsql": "CREATE TABLE visit (id bigint PRIMARY KEY);\n", "infra/main.tf": 'resource "aws_s3_bucket" "b" {\n  bucket = "x"\n}\n',
        "settings.gradle.kts": 'rootProject.name = "x"\n', "web/src/landing/legacy.ts": "\n".join(legacy),
    }, "base")
    git(repo, "checkout", "-q", "-b", "feat")
    vue2 = vue.replace('    <p class="row-7">{{ visit.field7 }}</p>', '    <p class="row-7" :title="label(visit)">{{ visit.field7 }}</p>')
    vue2 = vue2.replace("const value6 = computed(() => props.visit.field6 ?? 0);",
                        "const value6 = computed(() => (props.active ? props.visit.field6 : 0) ?? 0);")
    vue2 = vue2.replace("  .row-6 { margin: $gap * 6; color: #333; }", "  .row-6 { margin: $gap * 6; color: darken(#333, 10%); }")
    svelte2 = svelte.replace('  let item6: string = "v6";', "  let item6: string = `v${count}`;").replace("  <p>{item5}</p>", '  <p class="hot">{item5}</p>')
    commit(repo, {
        "web/src/components/VisitCard.vue": vue2, "web/src/routes/+page.svelte": svelte2, "web/src/pages/index.astro": astro,
        "Dockerfile": "FROM node:22-alpine\nWORKDIR /app\nCOPY . .\nRUN npm ci --omit=dev\n",
        "app/build.gradle": "plugins {\n  id 'java'\n  id 'application'\n}\n",
        "api/visit.proto": 'syntax = "proto3";\nmessage Visit {\n  int64 id = 1;\n  string name = 2;\n}\n',
        "web/.env.development": "API_URL=http://localhost:8080\nDEBUG=true\n",
        "db/schema.pgsql": "CREATE TABLE visit (id bigint PRIMARY KEY, name text NOT NULL);\n",
        "infra/main.tf": 'resource "aws_s3_bucket" "b" {\n  bucket = "y"\n}\n', "settings.gradle.kts": 'rootProject.name = "visits"\n',
        "web/src/landing/platforms.ts": platforms, "web/src/landing/legacy.ts": "\n".join(legacy2), "web/public/landing.html": landing,
    }, "feat")
    narrative = "<header><h1>Vue sample</h1></header>\n<!-- review-map:graph -->\n<footer>x</footer>\n"
    return {"page": str(page(d, repo, [("V", "main...feat", "V #7")], "Vue sample", narrative=narrative))}


# ---------------------------------------------------------------------------------------------------------------------
# addon: file names that are Object.prototype properties, a Vue script tag longer than git's funcname, and a node whose
# Dockerfile needs a language from cdnjs.


def _one_pr(repo: Path, base: dict[str, str], feat: dict[str, str]) -> Path:
    new_repo(repo)
    commit(repo, base, "base")
    git(repo, "checkout", "-q", "-b", "feat")
    commit(repo, feat, "feat")
    return repo


def addon(d: Path) -> dict:
    narrative = "<header><h1>Add-on fixtures</h1></header>\n<!-- review-map:graph -->\n"
    out = {}
    odd = {"src/x.constructor": "a = 1\n", "constructor": "b = 2\n", "src/__proto__": "c = 3\n", "src/a.toString": "d = 4\n",
           "src/y.hasOwnProperty": "e = 5\n", "src/ok.ts": "export const ok: number = 1;\n"}
    repo = _one_pr(d / "odd-repo", {"README.md": "# x\n"}, odd)
    (d / "odd").mkdir(parents=True, exist_ok=True)
    out["odd"] = str(page(d / "odd", repo, [("X", "main...feat", "X")], "Odd names", narrative=narrative))
    tag = '<script setup generic="T extends Record<string, unknown>, U extends Array<T> = Array<T>" lang="ts">'
    vue = "\n".join(["<template>", "  <p>{{ n0 }}</p>", "</template>", "", tag] + [f"const n{i}: number = {i};" for i in range(12)] + ["</script>", ""])
    repo = _one_pr(d / "vue-repo", {"Long.vue": vue}, {"Long.vue": vue.replace("const n8: number = 8;", "const n8: number = 80;")})
    (d / "vue").mkdir(parents=True, exist_ok=True)
    out["vue"] = str(page(d / "vue", repo, [("X", "main...feat", "X")], "Long vue tag", narrative=narrative))
    docker = ["FROM node:20-alpine"] + [f"RUN echo step {i} && apk add --no-cache pkg{i}" for i in range(200)] + ['CMD ["node", "server.js"]', ""]
    repo = _one_pr(d / "redraw-repo", {"README.md": "# x\n"}, {
        "deploy/Dockerfile": "\n".join(docker), "deploy/a.ts": "\n".join(f"export const a{i}: number = {i};" for i in range(30)) + "\n",
        "deploy/b.ts": 'export const b: string = "b";\n'})
    groups = d / "groups.json"
    groups.write_text(json.dumps([{"id": "deploy", "label": "deploy", "layer": "config", "pattern": "^deploy/"}]), encoding="utf-8")
    (d / "redraw").mkdir(parents=True, exist_ok=True)
    out["redraw"] = str(page(d / "redraw", repo, [("X", "main...feat", "X")], "redraw", narrative=narrative, extra=("--groups", groups)))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# sec: markup in every field a report takes from data, and a page whose diffs.json predates fingerprints.

IMG = '<img src=x onerror="window.__pwn=(window.__pwn||[]).concat({})">'


def sec(d: Path) -> dict:
    repo = new_repo(d / "xss-repo")
    commit(repo, {"README.md": "# x\n"}, "base")
    git(repo, "checkout", "-q", "-b", "feat")
    bad = IMG.format("'path'") + ".ts"
    commit(repo, {f"src/{bad}": "export const x: number = 1;\n", "src/svc.ts": "import { x } from './" + bad[:-3] + "';\nexport const y = x;\n"}, "feat")
    overlay = d / "xss-overlay.json"
    overlay.write_text(json.dumps({"nodes": {"X:src/svc.ts": {
        "label": "svc " + IMG.format("'label'"), "role": "role " + IMG.format("'role'"),
        "note": "<code>kept</code> " + IMG.format("'note'") + ' <a href="javascript:window.__pwn=[\'js\']">js</a> <a href="https://example.com/x">ok</a>'
                '<script>window.__pwn=["script"]</script><svg><a href="#x">s</a></svg>'}}}), encoding="utf-8")
    graph, diffs = d / "xss-graphs.json", d / "xss-diffs.json"
    script("build_graph.py", "--out", graph, "--pr", "X", repo, "main...feat", "--name", "X", "X " + IMG.format("'name'"),
           "--title", "X", "T " + IMG.format("'title'"), "--repo", "X", "acme/" + IMG.format("'repo'"), "--overlay", overlay, "--no-manifest")
    script("gen_diffs.py", "--graph", graph, "--out", diffs, "--pr", "X", repo, "main...feat", "--no-manifest")
    data = json.loads(graph.read_text(encoding="utf-8"))
    data["prs"][0]["nodes"][0]["added"] = IMG.format("'added'")  # counts are data too
    # An area and merges carry text too: the area's label, a "SHA" that is markup (dropped, bare or in an entry) beside
    # a real one (kept, in the older bare form).
    data["prs"][0]["clusters"] = [{"id": "c1", "label": "area " + IMG.format("'alabel'"), "order": 1}]
    for node in data["prs"][0]["nodes"]:
        node["cluster"] = "c1"
        node["conflict"] = ["abc1234", IMG.format("'conflict'"), {"sha": IMG.format("'csha'"), "kind": "picked", "lines": 3}]
    graph.write_text(json.dumps(data), encoding="utf-8")
    entries = json.loads(diffs.read_text(encoding="utf-8"))
    files = {e["path"]: e["fp"] for es in entries.values() for e in es}
    previous = d / "xss-previous.json"
    previous.write_text(json.dumps({"generation": 0, "tips": {"X": "1234567", "Y": "89abcde"},
                                    "files": {"X": {**{p: "0" * 12 for p in files}, "src/" + IMG.format("'removed'") + ".ts": "1" * 12},
                                              "Y": {IMG.format("'gonepr'"): "2" * 12}}}), encoding="utf-8")
    narr = d / "narrative.html"
    ref = html.escape("src/" + bad + ":1", quote=False)  # the markup-named file, referenced as text from a risk
    narr.write_text("<header><h1>Fixtures</h1></header>\n<!-- review-map:graph -->\n"
                    f'<section id="risks"><h2>Risks</h2><ul class="risk-list"><li class="sev-h">Odd name: <code>{ref}</code></li></ul></section>\n', encoding="utf-8")
    # validate.py refuses these values (a real report cannot carry them); the pages are built anyway so the viewer is
    # tested against them, and the fixture asserts that validate.py rejects exactly those fields, nothing else.
    bad_fields = ("node X1: conflict", "node X2: conflict")
    assemble(graph, diffs, narr, "xss", d / "xss.html", previous=previous, rejects=bad_fields)
    nofp = d / "nofp-diffs.json"
    nofp.write_text(json.dumps({k: [{kk: v for kk, v in e.items() if kk != "fp"} for e in es] for k, es in entries.items()}), encoding="utf-8")
    assemble(graph, nofp, narr, "nofp", d / "nofp.html", rejects=bad_fields)
    assemble(graph, nofp, narr, "nofp", d / "nofp-prev.html", previous=previous, rejects=bad_fields)
    # The words of a PR (its description quoted in claims, a plan's items) are data: a claim, a risk, and a list item that quote markup
    # stay text, a claim whose state is markup gets no chip (validate.py rejects it), and the copied PR description escapes `<`.
    evil = html.escape(IMG, quote=False)
    claims = d / "claims-narrative.html"
    claims.write_text(
        "<header><h1>Fixtures</h1></header>\n"
        f'<section id="brief" data-toc="Brief"><h2>Brief</h2><ul class="brief-users"><li>{evil}</li></ul>\n'
        f'<section id="claims" data-toc="Claims"><h3>Claims</h3><ul class="claims"><li data-claim="partly">"{evil}" <code>src/svc.ts:1</code></li>'
        f'<li data-claim="{html.escape(IMG)}">{evil} with a state that is markup</li></ul></section>\n'
        f'<section id="intent" data-toc="Intent"><h3>Not asked for</h3><ul class="extras"><li>{evil} <code>src/svc.ts:1</code></li></ul></section>\n'
        f'<ol class="brief-risks"><li id="risk-1" class="sev-h"><span class="sev">High</span> {evil}</li></ol></section>\n<!-- review-map:graph -->\n', encoding="utf-8")
    bad_claim = (*bad_fields, "data-claim=")
    assemble(graph, diffs, claims, "claims xss", d / "claims-xss.html", rejects=bad_claim, extra=("--mode", "review"))
    assemble(graph, diffs, claims, "intent xss", d / "intent-xss.html", rejects=bad_claim, extra=("--mode", "self"))
    # A colleague's PR context is data too: a check name, workflow, and link, and a thread's author and comments that are markup or an
    # unsafe link stay text on the page (a thread under its line, the CI block, the copied JSON). The graph's own bad fields are the
    # ones validate.py rejects.
    tip = git(repo, "rev-parse", "feat").strip()
    evil = IMG.format("'ctx'")
    context = d / "context-X.json"
    context.write_text(json.dumps({
        "schema": 1, "key": "X", "url": "https://github.com/acme/items/pull/1", "owner": "acme", "repo": "items", "number": 1, "title": evil, "body": evil,
        "author": evil, "baseRefName": "main", "headRefOid": tip, "issues": [],
        "checks": [{"name": evil, "workflow": evil, "state": "failed", "conclusion": "failure", "url": "javascript:window.__pwn=['check']"},
                   {"name": "http only", "workflow": "", "state": "pending", "conclusion": "", "url": "http://example.com/x"},
                   {"name": "ok " + evil, "workflow": "", "state": "passed", "conclusion": "success", "url": "https://example.com/ok"}],
        "threads": [{"id": evil, "isResolved": False, "isOutdated": False, "path": "src/svc.ts", "line": 1, "startLine": None, "side": "RIGHT",
                     "comments": [{"author": evil, "body": evil + "\n<script>window.__pwn=['thread']</script>", "url": "javascript:window.__pwn=['url']", "createdAt": evil},
                                  {"author": "ok", "body": "fine", "url": "https://example.com/c1", "createdAt": "2026-11-02T10:00:00Z"}]}]}), encoding="utf-8")
    ctx_narr = d / "context-narrative.html"
    ctx_narr.write_text("<header><h1>Fixtures</h1></header>\n"
                        f'<section id="brief" data-toc="Brief"><h2>Brief</h2><ol class="brief-risks"><li id="risk-1" class="sev-h"><span class="sev">High</span> {html.escape(evil, quote=False)}</li></ol></section>\n'
                        "<!-- review-map:graph -->\n", encoding="utf-8")
    assemble(graph, diffs, ctx_narr, "context xss", d / "context-xss.html", rejects=bad_fields, extra=("--mode", "review", "--context", f"X={context}"))
    return {"xss": str(d / "xss.html"), "nofp": str(d / "nofp.html"), "nofpPrev": str(d / "nofp-prev.html"),
            "claims": str(d / "claims-xss.html"), "intent": str(d / "intent-xss.html"), "context": str(d / "context-xss.html")}


# ---------------------------------------------------------------------------------------------------------------------
# plan: two stacked PRs for conflicts, narrative references, and the workspace. P has three authored areas, a generated
# file alone in its folder, docs and i18n, and two files resolved by hand in merges (and one resolved to one side);
# Q (on P) has no areas or conflicts, like a report from before them, two unchanged
# reference files (one beside its changed file, one alone in an authored area), and a pure rename (no changed lines). The narrative's risks
# name lines inside and outside the diff, a bare file name, a continuation, and references that must stay plain.

PLAN_NARRATIVE = """<header><h1>Plan sample</h1><p class="sub">Areas, conflicts, and references.</p></header>
<!-- review-map:graph -->
<section id="risks"><h2>Risks</h2>
<ul class="risk-list">
<li class="sev-h"><span class="who tag c-P">P</span><strong>Token lifetime.</strong> The TTL moved: <code>src/auth/session.ts:40</code>.</li>
<li class="sev-m"><span class="who tag c-P">P</span><strong>Rounding.</strong> See <code>invoice.ts:3-4</code> and <code>:8</code>.</li>
<li class="sev-l"><span class="who tag c-P">P</span><strong>Header.</strong> <code>src/auth/session.ts:2</code> sits outside the diff.</li>
<li class="sev-l"><span class="who tag c-Q">Q</span><strong>No references.</strong> <code>nowhere.ts:5</code>, <code>index.ts:1</code>, and <code>12:30</code> stay plain.</li>
</ul>
<p>Elsewhere: <code>token.ts:10-12</code>, and in a block <code>web/app.ts:1</code> inside <a href="#risks"><code>web/app.ts:2</code></a>.</p>
<pre class="code"><code>src/auth/session.ts:40</code></pre>
</section>
"""
# Merge resolutions as build_graph.py writes them: session.ts combined by hand in one merge and resolved to one side in
# another, invoice.ts combined by hand, token.ts only resolved to one side (no mark, no count; listed in its panel).
PLAN_CONFLICTS = {"src/auth/session.ts": [{"sha": "abc1234", "kind": "merged", "lines": 12}, {"sha": "def5678", "kind": "picked", "lines": 4}],
                  "src/billing/invoice.ts": [{"sha": "0badc0d1", "kind": "merged", "lines": 3}],
                  "src/auth/token.ts": [{"sha": "abc1234", "kind": "picked", "lines": 2}]}


def plan(d: Path) -> dict:
    repo = new_repo(d / "repo")
    session = [f"export const s{i} = {i};" for i in range(1, 61)]
    invoice = [f"export const i{k} = {k};" for k in range(1, 11)]
    commit(repo, {"README.md": "# plan\n", "src/auth/session.ts": "\n".join(session) + "\n", "src/billing/invoice.ts": "\n".join(invoice) + "\n",
                  "locales/en.json": '{"a": "b"}\n', "lib/consts.ts": "export const LIMIT = 10;\n", "web/theme.ts": "export const theme = 'dark';\n",
                  "styles/base.ts": "".join(f"export const c{i} = {i};\n" for i in range(12))}, "base")
    git(repo, "checkout", "-q", "-b", "feat/p")
    session[39] = "export const s40 = 4000;"
    for k in (3, 4, 8):
        invoice[k - 1] = f"export const i{k} = Math.round({k} * 100) / 100;"
    commit(repo, {
        "src/auth/session.ts": "\n".join(session) + "\n",
        "src/auth/token.ts": "import { s1 } from './session';\n" + "".join(f"export const t{i} = s1 + {i};\n" for i in range(2, 51)),
        "src/auth/index.ts": "export * from './session';\nexport * from './token';\n",
        "src/auth/session.spec.ts": "import { s40 } from './session';\ntest('ttl', () => expect(s40).toBe(4000));\n",
        "src/billing/invoice.ts": "\n".join(invoice) + "\n",
        "src/billing/index.ts": "export * from './invoice';\n",
        "src/billing/invoice.spec.ts": "import { i3 } from './invoice';\ntest('rounds', () => expect(i3).toBe(3));\n",
        "src/util/fmt.ts": "export const fmt = (n: number): string => n.toFixed(2);\n",
        "gen/api.ts": "".join(f"export const op{i} = '/api/{i}';\n" for i in range(30)),
        "locales/en.json": '{"a": "b", "ttl": "Session length"}\n',
        "docs/plan.md": "# Plan\n\nWhy the TTL changed.\n",
    }, "P")
    git(repo, "checkout", "-q", "-b", "feat/q")
    git(repo, "mv", "styles/base.ts", "styles/main.ts")  # a pure rename: a changed file with no changed lines
    commit(repo, {"web/app.ts": "import { s40 } from '../src/auth/index';\nexport const app = () => s40;\n",
                  "web/app.spec.ts": "import { app } from './app';\ntest('app', () => expect(app()).toBe(4000));\n"}, "Q")
    overlay = d / "overlay.json"
    overlay.write_text(json.dumps({
        "clusters": {"auth": {"label": "Sign-in", "order": 1}, "billing": {"label": "Billing", "order": 2}, "util": {"label": "Utilities", "order": 3},
                     "ref": {"label": "Reference", "order": 4}},
        "nodes": {"P:src/auth/session.ts": {"cluster": "auth"}, "P:src/auth/token.ts": {"cluster": "auth"}, "P:src/auth/index.ts": {"cluster": "auth"},
                  "P:src/billing/invoice.ts": {"cluster": "billing"}, "P:src/billing/index.ts": {"cluster": "billing"},
                  "P:src/util/fmt.ts": {"cluster": "util"}, "Q:lib/consts.ts": {"cluster": "ref"}},
        # Unchanged reference files in Q: one beside web/app.ts, one alone in the authored area "ref" (an area of nothing but references).
        "extraNodes": [{"pr": "Q", "path": "web/theme.ts"}, {"pr": "Q", "path": "lib/consts.ts"}],
    }), encoding="utf-8")
    graph, diffs, narr, out = d / "graphs.json", d / "diffs.json", d / "narrative.html", d / "review.html"
    prs = [("P", "main...feat/p", "P #11"), ("Q", "feat/p...feat/q", "Q #12")]
    args: list[object] = ["--out", graph, "--overlay", overlay]
    for key, rng, name in prs:
        args += ["--pr", key, repo, rng, "--name", key, name]
    script("build_graph.py", *args, "--no-manifest")
    # The data side's merge resolutions, as build_graph.py writes them in a repository with merges.
    data = json.loads(graph.read_text(encoding="utf-8"))
    for n in data["prs"][0]["nodes"]:
        if n["path"] in PLAN_CONFLICTS:
            n["conflict"] = PLAN_CONFLICTS[n["path"]]
    graph.write_text(json.dumps(data), encoding="utf-8")
    args = ["--graph", graph, "--out", diffs]
    for key, rng, _ in prs:
        args += ["--pr", key, repo, rng]
    script("gen_diffs.py", *args, "--strict", "--no-manifest")
    narr.write_text(PLAN_NARRATIVE, encoding="utf-8")
    assemble(graph, diffs, narr, "Plan sample", out)
    pl = d / "review-pl.html"
    assemble(graph, diffs, narr, "Plan sample", pl, lang="pl")
    # All 11 files of P combined by hand is more than 10 (the marks hide); 10 of them is not (they show).
    return {"page": str(out), "pl": str(pl), **merged_pages(d, "Plan sample", (11, 10))}


# ---------------------------------------------------------------------------------------------------------------------
# The refresh demo: two stacked PRs, A (feat/items on main) and B (feat/web on feat/items), built at v1, then moved the
# way a fix round moves them. Fixed commit dates keep the SHAs the same on every run.

DEMO_OVERLAY = {"nodes": {
    "A:src/service.ts": {"role": "Lists items a page at a time; prices through the legacy helper"},
    "A:src/controller.ts": {"role": "GET /items handler"},
    "A:src/types.ts": {"role": "Item and Page types"},
    "A:src/format.ts": {"role": "Item label for the list"},
    "A:src/legacy.ts": {"role": "Legacy label switched to a template string"},
    "A:src/service.spec.ts": {"role": "Paging test"},
    "B:web/app.tsx": {"role": "Renders the item list"},
    "B:web/app.spec.tsx": {"role": "Render test"},
}}
LEGACY = """// Legacy pricing helpers, kept for old callers.
export const TAX = 0.23;

export function gross(net: number): number {
  return Math.round(net * (1 + TAX) * 100) / 100;
}

export function legacyLabel(id: number): string {
  return 'item-' + id;
}
"""
SERVICE_V1 = """import type { Item, Page } from './types';
import { gross } from './legacy';

const ITEMS: Item[] = [
  { id: 1, name: 'Apple' },
  { id: 2, name: 'Pear' },
];

export function listItems(offset: number, limit: number): Page<Item> {
  const items = ITEMS.slice(offset, offset + limit);
  return { items, total: ITEMS.length };
}

export function priceOf(net: number): number {
  return gross(net);
}
"""
CONTROLLER_V1 = """import { listItems } from './service';
import { formatItem } from './format';

export function handleList(query: { offset?: string; limit?: string }) {
  const offset = Number(query.offset ?? 0);
  const limit = Number(query.limit ?? 20);
  const page = listItems(offset, limit);
  return { status: 200, body: page.items.map(formatItem) };
}
"""
SERVICE_V2 = """import type { Item, Page } from './types';
import { gross } from './legacy';
import { cached } from './cache';

const ITEMS: Item[] = [
  { id: 1, name: 'Apple', price: 2 },
  { id: 2, name: 'Pear', price: 3 },
];

/** Default page size when the caller gives none. */
export const PAGE = 20;

export function listItems(offset: number, limit: number): Page<Item> {
  const items = ITEMS.slice(offset, offset + limit);
  return { items, total: ITEMS.length };
}

export function priceOf(net: number): number {
  return cached(net, gross);
}
"""
CONTROLLER_V2 = """import { listItems, PAGE } from './service';

export function handleList(query: { offset?: string; limit?: string }) {
  const offset = Math.max(0, parseInt(query.offset ?? '0', 10) || 0);
  const limit = Math.min(100, parseInt(query.limit ?? String(PAGE), 10) || PAGE);
  const page = listItems(offset, limit);
  return { status: 200, body: page.items.map((item) => `#${item.id} ${item.name}`) };
}
"""
CACHE = """const memo = new Map<number, number>();

export function cached(key: number, compute: (key: number) => number): number {
  if (!memo.has(key)) memo.set(key, compute(key));
  return memo.get(key)!;
}
"""


def _demo_env(date: str) -> dict:
    return {**ENV, "GIT_AUTHOR_NAME": "demo", "GIT_AUTHOR_EMAIL": "demo@example.com", "GIT_COMMITTER_NAME": "demo",
            "GIT_COMMITTER_EMAIL": "demo@example.com", "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}


def _demo_commit(repo: Path, message: str, date: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message, env=_demo_env(date))


def _demo_tips(repo: Path) -> dict:
    return {"A": git(repo, "rev-parse", "--short", "feat/items").strip(), "B": git(repo, "rev-parse", "--short", "feat/web").strip()}


def _demo_build(demo: Path, out: Path) -> None:
    """build_graph -> gen_diffs -> assemble -> validate in `out`, with the inputs build-v1 uses (the manifest is written)."""
    repo = demo / "repo"
    script("build_graph.py", "--out", "graphs.json", "--pr", "A", repo, "main...feat/items", "--name", "A", "A #1",
           "--pr", "B", repo, "feat/items...feat/web", "--name", "B", "B #2", "--title", "A", "Items service", "--title", "B", "Web app",
           "--overlay", "overlay.json", cwd=out)
    script("gen_diffs.py", "--graph", "graphs.json", "--out", "diffs.json", "--pr", "A", repo, "main...feat/items",
           "--pr", "B", repo, "feat/items...feat/web", "--strict", cwd=out)
    script("assemble.py", "--graph", "graphs.json", "--diffs", "diffs.json", "--narrative", "narrative.html",
           "--title", "Refresh demo", "--lang", "en", "--target", "local", "--out", "review.html", cwd=out)
    validate(out / "review.html")


def demo_v1(demo: Path) -> dict:
    """(Re)create the demo repository and build report v1 into demo/scratch/review.html."""
    repo, scratch = demo / "repo", demo / "scratch"
    shutil.rmtree(repo, ignore_errors=True)
    shutil.rmtree(scratch, ignore_errors=True)
    scratch.mkdir(parents=True)
    new_repo(repo)
    write(repo, {"README.md": "# Items demo\n", "src/legacy.ts": LEGACY})
    _demo_commit(repo, "base", "2026-10-01T10:00:00Z")
    git(repo, "checkout", "-q", "-b", "feat/items")
    write(repo, {
        "src/types.ts": "export type Item = { id: number; name: string };\nexport type Page<T> = { items: T[]; total: number };\n",
        "src/format.ts": "import type { Item } from './types';\n\nexport function formatItem(item: Item): string {\n  return `#${item.id} ${item.name}`;\n}\n",
        "src/service.ts": SERVICE_V1, "src/controller.ts": CONTROLLER_V1,
        "src/service.spec.ts": "import { listItems } from './service';\n\ntest('lists the first page', () => {\n"
                               "  expect(listItems(0, 1).items).toHaveLength(1);\n});\n",
        "src/legacy.ts": LEGACY.replace("'item-' + id", "`item-${id}`"),
    })
    _demo_commit(repo, "feat: items service and controller", "2026-10-02T10:00:00Z")
    git(repo, "checkout", "-q", "-b", "feat/web")
    write(repo, {
        "web/app.tsx": "import { handleList } from '../src/controller';\n\nexport function App() {\n"
                       "  const res = handleList({ limit: '10' });\n  return res.body.join('\\n');\n}\n",
        "web/app.spec.tsx": "import { App } from './app';\n\ntest('renders items', () => {\n  expect(App()).toContain('Apple');\n});\n",
    })
    _demo_commit(repo, "feat: web app", "2026-10-03T10:00:00Z")
    git(repo, "checkout", "-q", "main")
    tips = _demo_tips(repo)
    (scratch / "overlay.json").write_text(json.dumps(DEMO_OVERLAY, indent=1) + "\n", encoding="utf-8")
    (scratch / "narrative.html").write_text(
        '<header><h1>Items demo</h1><p class="sub">Two stacked PRs used to try refresh.py: the items service (A) and the web app on top of it (B).</p></header>\n'
        "<!-- review-map:graph -->\n"
        '<section id="verify" data-toc="Before merging"><h2>Before merging</h2><h3>Verified</h3><ul>\n'
        f'<li>At A <code>{tips["A"]}</code> and B <code>{tips["B"]}</code>: demo only; nothing was run.</li></ul></section>\n', encoding="utf-8")
    _demo_build(demo, scratch)
    return tips


def demo_move(demo: Path) -> dict:
    """Move the demo branches the way a fix round does (see the module docstring of the refresh checks)."""
    repo = demo / "repo"
    if git(repo, "tag", "-l", "demo-v2").strip():
        raise SystemExit("the demo branches already moved; run demo-v1 to start over")
    old_items = git(repo, "rev-parse", "feat/items").strip()
    git(repo, "checkout", "-q", "main")
    legacy = (repo / "src" / "legacy.ts").read_text(encoding="utf-8")
    write(repo, {"src/legacy.ts": "// Owned by the billing team.\n// Do not add new callers.\n\n" + legacy})
    _demo_commit(repo, "docs: legacy ownership", "2026-10-11T10:00:00Z")
    rebase_env = {**_demo_env("2026-10-15T10:00:00Z")}
    rebase_env.pop("GIT_AUTHOR_DATE")
    git(repo, "rebase", "-q", "main", "feat/items", env=rebase_env)
    write(repo, {
        "src/types.ts": "/** One sellable item. */\nexport type Item = { id: number; name: string; price: number };\n"
                        "export type Page<T> = { items: T[]; total: number };\n",
        "src/service.ts": SERVICE_V2, "src/cache.ts": CACHE, "src/controller.ts": CONTROLLER_V2,
    })
    git(repo, "rm", "-q", "src/format.ts")
    _demo_commit(repo, "fix: review round 1", "2026-10-12T10:00:00Z")
    git(repo, "rebase", "-q", "--onto", "feat/items", old_items, "feat/web", env=rebase_env)
    git(repo, "checkout", "-q", "main")
    git(repo, "tag", "demo-v2")
    return _demo_tips(repo)


def demo_rebuild(demo: Path, out: Path | None = None) -> dict:
    """Rebuild the demo page by hand into `out` (no refresh.py, no --previous); inputs come from demo/scratch."""
    out = out or demo / "scratch"
    out.mkdir(parents=True, exist_ok=True)
    for name in ("overlay.json", "narrative.html"):
        if not (out / name).exists():
            shutil.copyfile(demo / "scratch" / name, out / name)
    _demo_build(demo, out)
    return _demo_tips(demo / "repo")


# ---------------------------------------------------------------------------------------------------------------------
# theme: one two-PR report as a local document (review.html) and as an Artifact fragment (artifact.html), with every
# narrative building block and two mermaid diagrams (one with a <br/> and an escaped "<" in a label).

THEME_NARRATIVE = """<header><h1>Theme fixture</h1><p class="sub">Every building block, in light and dark.</p></header>
<section id="cards" data-toc="Cards">
  <h2>Cards (the older building blocks)</h2>
  <p class="lead">A ships first.</p>
  <div class="grid-4">
    <div class="pr-card c-A"><span class="k">A · api</span><span class="t">A #1</span><span class="meta">base <code>main</code> · 6 files</span><ul><li>Adds the service</li></ul></div>
    <div class="pr-card c-B"><span class="k">B · web</span><span class="t">B #2</span><span class="meta">base <code>feat/a</code> · 2 files</span><ul><li>Renders it</li></ul></div>
  </div>
  <div class="callout warn"><strong>Branch history:</strong> merge commits.</div>
</section>
<!-- review-map:graph -->
<section id="arch">
  <h2>Architecture</h2>
  <div class="diagram">
<pre class="mermaid">
flowchart LR
  S["service<br/>a &lt; b"] --> W["web"]
</pre>
  </div>
  <div class="cols-2" style="margin-top:16px"><div class="panel"><h4>Boundaries</h4><ul><li>One</li></ul></div><div class="panel"><h4>Owners</h4><ol class="steps c-A"><li><span><strong>Dedupe</strong>: first wins.</span></li></ol></div></div>
</section>
<section id="flow">
  <h2>Request flow</h2>
  <div class="diagram">
<pre class="mermaid">
sequenceDiagram
  participant W as web
  participant A as api
  W->>A: GET /items
  A-->>W: 200
</pre>
  </div>
  <div class="tbl"><table><thead><tr><th>Situation</th><th>Result</th></tr></thead><tbody><tr><td>Unknown id</td><td class="num">404</td></tr></tbody></table></div>
  <pre class="code">const a = 1;</pre>
</section>
<section id="pr-A" data-toc="PR A"><h2><span class="tag c-A">A</span> Service</h2><p><button type="button" class="tag c-A" data-gopen="A"></button></p>
  <details><summary>Files (2)</summary><div class="body"><ul class="files"><li><span class="path">src/service.ts</span><span class="d">+3</span><span class="role">The service</span></li></ul></div></details>
</section>
<section id="risks">
  <h2>Risks</h2>
  <ul class="risk-list">
    <li class="sev-h"><span class="who tag c-A">A</span><strong>Deploy order.</strong> Why (<code>src/service.ts:1</code>).</li>
    <li class="sev-m"><span class="who tag c-B">B</span><strong>Copy.</strong> Text.</li>
    <li class="sev-l"><span class="who tag c-B">B</span><strong>Spacing.</strong> Text.</li>
  </ul>
</section>
<section id="verify">
  <h2>Verification</h2>
  <div class="callout ok"><strong>Ran:</strong> unit tests.</div>
  <div class="callout risk"><strong>Not run:</strong> e2e.</div>
  <p><span class="pill ok">ok</span> <span class="pill warn">warn</span> <span class="pill risk">risk</span></p>
</section>
<footer>As of today.</footer>
"""


def theme(d: Path) -> dict:
    repo = new_repo(d / "repo")
    commit(repo, {"README.md": "# theme\n"}, "base")
    git(repo, "checkout", "-q", "-b", "feat/a")
    commit(repo, {
        "src/types.ts": "export interface Item { id: string; }\n",
        "src/service.ts": "import { Item } from './types';\nexport const list = (): Item[] => [];\nexport const one = 1;\n",
        "src/service.spec.ts": "import { list } from './service';\ntest('list', () => expect(list()).toEqual([]));\n",
        "config/app.yaml": "items:\n  limit: 10\n",
        "docs/items.md": "# Items\n",
        "locales/en.json": '{"items": "Items"}\n',
    }, "A")
    git(repo, "checkout", "-q", "-b", "feat/b")
    commit(repo, {"web/app.tsx": "import { list } from '../src/service';\nexport const App = () => list().length;\n",
                  "web/app.spec.tsx": "import { App } from './app';\ntest('app', () => expect(App()).toBe(0));\n"}, "B")
    out = page(d, repo, [("A", "main...feat/a", "A #1"), ("B", "feat/a...feat/b", "B #2")], "Theme fixture", narrative=THEME_NARRATIVE)
    artifact = d / "artifact.html"
    script("assemble.py", "--graph", d / "graphs.json", "--diffs", d / "diffs.json", "--narrative", d / "narrative.html",
           "--title", "Theme fixture", "--lang", "en", "--target", "artifact", "--out", artifact, "--no-manifest")
    validate(artifact)
    return {"page": str(out), "artifact": str(artifact)}


# ---------------------------------------------------------------------------------------------------------------------
# brief: the page of a large change (four stacked PRs: a migration, a session file the overlay marks risky with focus
# ranges, an old-side focus on a deleted file, a migration with a long name, tests, a lockfile, translations, docs) with its brief and generated budget,
# and the page of a small change (one PR of three files) with a brief and no budget. The risks carry ids (risk-N) and the decisions
# options (data-option) for the verdicts; the first page has no spot-check (its queue is the one the overlay suite counts), and a
# third page ("spot": the same brief over another repository whose skim files include source of 15 lines or more) has the default
# three-file spot-check.

BRIEF_NARRATIVE = """<header><h1>Brief sample</h1><p class="sub">Four PRs.</p></header>
<section id="brief" data-toc="Brief">
  <h2>Brief</h2>
  <ul class="brief-users"><li>Staff see which clinic a session belongs to.</li><li>Old exports stop working.</li></ul>
  <h3>Contracts</h3>
  <div class="tbl"><table class="contracts">
    <thead><tr><th>Kind</th><th>What</th><th>PR</th><th>Code</th></tr></thead>
    <tbody>
      <tr><td class="kind">Migration</td><td>Adds <code>visits.slot_id</code>, NOT NULL, no default</td><td><span class="who tag c-A">A</span></td><td><code>db/migrations/0042_slot.sql:1-8</code></td></tr>
      <tr><td class="kind">Route</td><td><code>GET /items</code> returns 404 for an unknown clinic</td><td><span class="who tag c-B">B</span></td><td><code>src/api/items.ts:3-6</code></td></tr>
    </tbody>
  </table></div>
  <h3>Risks</h3>
  <ol class="brief-risks">
    <li id="risk-1" class="sev-h"><span class="sev">High</span> <span class="who tag c-A">A</span> The tenant check is gone, so a token of one clinic opens another's data <code>src/auth/session.ts:5-9</code></li>
    <li id="risk-2" class="sev-m"><span class="sev">Medium</span> <span class="who tag c-B">B</span> A retry after the timeout can list items twice <code>src/api/items.ts:3-6</code></li>
    <li id="risk-3" class="sev-l"><span class="sev">Low</span> <span class="who tag c-C">C</span> The list shows a blank row for an empty name <code>web/ItemList.tsx:2-3</code></li>
  </ol>
  <h3>Never tested</h3>
  <ul class="gaps"><li>The four PRs were never run together.</li></ul>
  <h3>Decisions</h3>
  <ol class="brief-decisions"><li><a href="#dec-1">Ship the 404 for an unknown clinic now, or behind a flag?</a></li>
    <li><a href="#dec-2">Keep the 3 s timeout?</a></li><li><a href="#dec-3">Rename the route?</a></li></ol>
</section>
<!-- review-map:graph -->
<section id="pr-A"><h2>PR A</h2><p><button type="button" class="tag c-A" data-gopen="A"></button></p></section>
<section id="before-merging" data-toc="Before merging"><h2>Before merging</h2>
  <h3>Decisions for you</h3>
  <ol class="decisions"><li id="dec-1"><span class="who tag c-B">B</span><p class="q">Ship the 404 for an unknown clinic now, or behind a flag?</p>
    <p class="rec none"><strong>No recommendation:</strong> no data on callers.</p>
    <ul class="alts"><li data-option="Now">Now: callers see the 404 at once.</li><li data-option="Behind a flag">Behind a flag: the 404 path stays untested.</li></ul>
    <p class="refs"><code>src/api/items.ts:3-6</code> <code>src/api/items.test.ts:1-2</code></p></li>
    <li id="dec-2"><span class="who tag c-B">B</span><p class="q">Keep the 3 s timeout?</p>
    <p class="rec" data-option="Keep 3 s"><strong>Recommended:</strong> keep it; the upstream answers in 400 ms.</p>
    <ul class="alts"><li data-option="6 s">6 s: the page waits longer.</li></ul></li>
    <li id="dec-3"><span class="who tag c-C">C</span><p class="q">Rename the route?</p>
    <p class="rec none"><strong>No recommendation:</strong> a matter of taste.</p></li></ol>
</section>
<footer>As of today.</footer>
"""
# The same brief for a colleague's change (assemble.py --mode review): the cards of "Before merging" are the author's choices, the
# author's option marked data-chosen (dec-2 with an empty value, so the viewer takes the label from the text).
REVIEW_DECISIONS = """<h3>Author's choices</h3>
  <ol class="decisions"><li id="dec-1"><span class="who tag c-B">B</span><p class="q">Ship the 404 for an unknown clinic now, or behind a flag?</p>
    <p class="rec" data-chosen="Behind a flag"><strong>Author chose:</strong> behind a flag; the 404 path stays untested.</p>
    <ul class="alts"><li>Now: callers see the 404 at once.</li></ul>
    <p class="refs"><code>src/api/items.ts:3-6</code> <code>src/api/items.test.ts:1-2</code></p></li>
    <li id="dec-2"><span class="who tag c-B">B</span><p class="q">Keep the 3 s timeout?</p>
    <p class="rec" data-chosen><strong>Author chose:</strong> keep 3 s</p>
    <ul class="alts"><li>6 s: the page waits longer.</li></ul></li>
    <li id="dec-3"><span class="who tag c-C">C</span><p class="q">Rename the route?</p>
    <p class="rec" data-chosen="Keep the name"><strong>Author chose:</strong> keep the name.</p></li></ol>"""
REVIEW_NARRATIVE = re.sub(r'<h3>Decisions for you</h3>\s*<ol class="decisions">.*?</ol>', lambda _: REVIEW_DECISIONS, BRIEF_NARRATIVE, flags=re.DOTALL).replace(
    "Brief sample", "Review sample")
assert "data-chosen" in REVIEW_NARRATIVE
# The same briefs with fixes on two risks: risk-2 can be fixed in two ways (the first recommended, its text with a code link), risk-3 in three
# (none recommended); risk-1 has one way and stays as it was.
RISK2 = '<li id="risk-2" class="sev-m"><span class="sev">Medium</span> <span class="who tag c-B">B</span> A retry after the timeout can list items twice <code>src/api/items.ts:3-6</code></li>'
RISK3 = '<li id="risk-3" class="sev-l"><span class="sev">Low</span> <span class="who tag c-C">C</span> The list shows a blank row for an empty name <code>web/ItemList.tsx:2-3</code></li>'
assert RISK2 in BRIEF_NARRATIVE and RISK3 in BRIEF_NARRATIVE
FIX_RISK2 = RISK2[:-len("</li>")] + """
      <details class="risk-fixes"><summary>Fixes (2)</summary><ul>
        <li data-fix="Dedupe" class="rec">Recommended: drop repeats by id on the server <code>src/api/items.ts:8-9</code>; costs one sort.</li>
        <li data-fix="Longer timeout">Raise the timeout to 6 s; errors show later.</li>
      </ul></details></li>"""
FIX_RISK3 = RISK3[:-len("</li>")] + """
      <details class="risk-fixes"><summary>Fixes (3)</summary><ul>
        <li data-fix="Hide row">Hide the row.</li><li data-fix="Placeholder">Show a placeholder name.</li><li data-fix="Trim name">Reject empty names on save.</li>
      </ul></details></li>"""
FIXES_NARRATIVE = BRIEF_NARRATIVE.replace(RISK2, FIX_RISK2).replace(RISK3, FIX_RISK3).replace("Brief sample", "Fixes sample")
FIXES_REVIEW_NARRATIVE = REVIEW_NARRATIVE.replace(RISK2, FIX_RISK2).replace(RISK3, FIX_RISK3).replace("Review sample", "Fixes review sample")

# The brief of a colleague's change with its claims (assemble.py --mode review), and of your own with the intent lists (self): the
# viewer's chips, the copied review and fix brief, and the PR description (Not tested, Verification) are read from these.
CLAIMS_BLOCK = """<section id="claims" data-toc="Claims"><h3>Claims</h3><ul class="claims">
    <li data-claim="verified">"Sessions are checked per clinic" <code>src/auth/session.ts:5-9</code></li>
    <li data-claim="partly">"Retries are bounded": only the loader <code>src/api/items.ts:3-6</code></li>
    <li data-claim="missing">"Old exports still work": searched <code>git grep export</code>, nothing</li></ul></section>
  """
INTENT_BLOCK = """<section id="intent" data-toc="Intent"><h3>Not asked for</h3><ul class="extras">
    <li>Debug output left in the item loader <code>src/api/items.ts:1-2</code></li><li>An unrelated rename of the list component</li></ul>
    <h3>Planned but missing</h3><ul class="missing">
    <li>Plan item 3, "retry on 502": nothing found by <code>git grep retry</code></li><li>The note for the new route <code>docs/notes.md:1-3</code></li></ul></section>
  """
VERIF_BLOCK = """<h3>Verification</h3><div class="tbl"><table class="verif"><thead><tr><th>PR</th><th>Tests</th></tr></thead>
    <tbody><tr><td><span class="tag c-A">A</span></td><td class="v-ran">ran</td></tr><tr><td><span class="tag c-B">B</span></td><td class="v-not">not run</td></tr></tbody></table></div>
</section>
<footer>"""
CLAIMS_NARRATIVE = REVIEW_NARRATIVE.replace("<h3>Contracts</h3>", CLAIMS_BLOCK + "<h3>Contracts</h3>", 1).replace("Review sample", "Claims sample")
INTENT_NARRATIVE = (BRIEF_NARRATIVE.replace("<h3>Contracts</h3>", INTENT_BLOCK + "<h3>Contracts</h3>", 1)
                    .replace("</section>\n<footer>", VERIF_BLOCK, 1).replace("Brief sample", "Intent sample"))
assert 'data-claim="partly"' in CLAIMS_NARRATIVE and 'class="missing"' in INTENT_NARRATIVE and 'class="verif"' in INTENT_NARRATIVE

SMALL_NARRATIVE = """<header><h1>Small change</h1></header>
<section id="brief" data-toc="Brief"><h2>Brief</h2><ul class="brief-users"><li>Items are listed sorted by name.</li></ul>
  <h3>Risks</h3><ol class="brief-risks"><li class="sev-m"><span class="sev">Medium</span> <span class="who tag c-S">S</span> Sorting is case-sensitive <code>src/sort.ts:2-3</code></li></ol></section>
<!-- review-map:graph -->
<section id="before-merging"><h2>Before merging</h2><h3>Decisions for you</h3><p>None.</p></section>
"""


def brief(d: Path) -> dict:
    repo = new_repo(d / "repo")
    commit(repo, {"README.md": "# x\n", "src/auth/legacy.ts": "".join(f"export const l{i} = {i};\n" for i in range(10))}, "base")
    git(repo, "checkout", "-q", "-b", "feat/a")
    commit(repo, {
        "db/migrations/0042_slot.sql": "".join(f"ALTER TABLE visits ADD COLUMN c{i} text;\n" for i in range(8)),
        "src/auth/session.ts": "".join(f"export const s{i} = {i};\n" for i in range(20)),
        "src/auth/session.test.ts": "import { s1 } from './session';\ntest('s', () => expect(s1).toBe(1));\ntest('t', () => 1);\n",
    }, "A")
    git(repo, "checkout", "-q", "-b", "feat/b")
    commit(repo, {
        "src/api/items.ts": "import { s1 } from '../auth/session';\n" + "".join(f"export const i{i} = s1 + {i};\n" for i in range(11)),
        "src/api/items.test.ts": "import { i1 } from './items';\ntest('i', () => expect(i1).toBe(2));\ntest('j', () => 1);\n",
        "package-lock.json": "".join(f'{{"line": {i}}}\n' for i in range(30)),
        "database/migrations/2026_11_16_193657_add_link_to_tasks_routines_and_agenda_items_tables.php": "<?php\nreturn new class {};\n",
    }, "B")
    git(repo, "checkout", "-q", "-b", "feat/c")
    commit(repo, {"web/ItemList.tsx": "import { i1 } from '../src/api/items';\nexport const ItemList = () => i1;\n" + "".join(f"// row {i}\n" for i in range(4)),
                  "web/locales/en.json": '{"items": "Items"}\n'}, "C")
    git(repo, "checkout", "-q", "-b", "feat/d")
    git(repo, "rm", "-q", "src/auth/legacy.ts")
    commit(repo, {"docs/notes.md": "# Notes\n\nDone.\n"}, "D")
    overlay = d / "overlay.json"
    overlay.write_text(json.dumps({"nodes": {
        "A:src/auth/session.ts": {"role": "Session check", "attention": "risky", "focus": [{"start": 5, "end": 9, "why": "Tenant check dropped"}]},
        "D:src/auth/legacy.ts": {"attention": "risky", "focus": [{"start": 2, "end": 4, "why": "Removed check", "side": "old"}]}}}), encoding="utf-8")
    prs = [("A", "main...feat/a", "A #1"), ("B", "feat/a...feat/b", "B #2"), ("C", "feat/b...feat/c", "C #3"), ("D", "feat/c...feat/d", "D #4")]
    large = page(d, repo, prs, "Brief sample", overlay=overlay, narrative=BRIEF_NARRATIVE, assemble_extra=("--spot-check", "0"))
    small_dir = d / "small"
    small_dir.mkdir()
    repo = new_repo(small_dir / "repo")
    commit(repo, {"README.md": "# x\n"}, "base")
    git(repo, "checkout", "-q", "-b", "feat/s")
    commit(repo, {"src/sort.ts": "export const sort = (a: string[]) => a.slice().sort();\nexport const first = (a: string[]) => sort(a)[0];\n",
                  "src/sort.test.ts": "import { sort } from './sort';\ntest('sort', () => expect(sort(['b', 'a'])).toEqual(['a', 'b']));\n",
                  "src/index.ts": "export { sort } from './sort';\n"}, "S")
    small = page(small_dir, repo, [("S", "main...feat/s", "S #5")], "Small sample", narrative=SMALL_NARRATIVE)
    (small_dir / "ids").mkdir()  # the same change with an id on its risk, so the page has a progress line and its buttons
    (small_dir / "ids" / "narrative.html").write_text(SMALL_NARRATIVE.replace('<li class="sev-m">', '<li id="risk-1" class="sev-m">'), encoding="utf-8")
    ids_graph = json.loads((small_dir / "graphs.json").read_text(encoding="utf-8"))
    for node in ids_graph["prs"][0]["nodes"]:  # a role on one file and a note on another: "Where to start" says why
        if node["path"] == "src/sort.ts":
            node["role"] = "Sorts a copy by name"
        if node["path"] == "src/index.ts":
            node["note"] = "Re-exports <b>sort</b>"
    (small_dir / "ids" / "graphs.json").write_text(json.dumps(ids_graph), encoding="utf-8")
    assemble(small_dir / "ids" / "graphs.json", small_dir / "diffs.json", small_dir / "ids" / "narrative.html", "Small sample", small_dir / "ids" / "review.html")
    spot_dir = d / "spot"
    spot_dir.mkdir()
    repo = new_repo(spot_dir / "repo")
    commit(repo, {"README.md": "# x\n"}, "base")
    git(repo, "checkout", "-q", "-b", "feat/a")
    commit(repo, {
        "db/migrations/0042_slot.sql": "".join(f"ALTER TABLE visits ADD COLUMN c{i} text;\n" for i in range(8)),
        "src/auth/session.ts": "".join(f"export const s{i} = {i};\n" for i in range(20)),
        "src/auth/session.test.ts": "import { s1 } from './session';\ntest('s', () => expect(s1).toBe(1));\n",
        "src/util/format.ts": "".join(f"export const f{i} = (x: string) => x + {i};\n" for i in range(20)),
    }, "A")
    git(repo, "checkout", "-q", "-b", "feat/b")
    commit(repo, {
        "src/api/items.ts": "import { s1 } from '../auth/session';\n" + "".join(f"export const i{i} = s1 + {i};\n" for i in range(11)),
        "src/api/items.test.ts": "import { i1 } from './items';\n" + "".join(f"test('i{i}', () => expect(i1).toBe(2));\n" for i in range(15)),
        "src/api/routes.ts": "".join(f"export const r{i} = '/r{i}';\n" for i in range(15)),
    }, "B")
    git(repo, "checkout", "-q", "-b", "feat/c")
    commit(repo, {"web/ItemList.tsx": "import { i1 } from '../src/api/items';\nexport const ItemList = () => i1;\n" + "".join(f"// row {i}\n" for i in range(4)),
                  "web/ItemList.test.tsx": "import { ItemList } from './ItemList';\ntest('l', () => ItemList());\ntest('m', () => 1);\n"}, "C")
    overlay = spot_dir / "overlay.json"
    overlay.write_text(json.dumps({"size": "large", "nodes": {
        "A:src/auth/session.ts": {"role": "Session check", "attention": "risky", "focus": [{"start": 5, "end": 9, "why": "Tenant check dropped"}]},
        "A:src/util/format.ts": {"attention": "pattern"}, "B:src/api/routes.ts": {"attention": "pattern"}}}), encoding="utf-8")
    spot = page(spot_dir, repo, [("A", "main...feat/a", "A #1"), ("B", "feat/a...feat/b", "B #2"), ("C", "feat/b...feat/c", "C #3")], "Spot sample",
                overlay=overlay, narrative=BRIEF_NARRATIVE)
    review_dir = d / "review-mode"
    review_dir.mkdir()
    (review_dir / "narrative.html").write_text(REVIEW_NARRATIVE, encoding="utf-8")
    assemble(d / "graphs.json", d / "diffs.json", review_dir / "narrative.html", "Review sample", review_dir / "review.html",
             extra=("--mode", "review", "--spot-check", "0"))
    (review_dir / "no-mode").mkdir()
    page_text = (d / "review.html").read_text(encoding="utf-8")
    assert '"mode":"self"' in page_text  # a page built before modes has no mode: the viewer reads it as self
    (review_dir / "no-mode" / "review.html").write_text(page_text.replace('"mode":"self",', ""), encoding="utf-8")
    (review_dir / "spot").mkdir()
    (review_dir / "spot" / "narrative.html").write_text(REVIEW_NARRATIVE, encoding="utf-8")
    assemble(spot_dir / "graphs.json", spot_dir / "diffs.json", review_dir / "spot" / "narrative.html", "Review sample", review_dir / "spot" / "review.html",
             extra=("--mode", "review"))
    for name, narrative, mode in (("intent", INTENT_NARRATIVE, "self"), ("claims", CLAIMS_NARRATIVE, "review")):
        (d / name).mkdir()
        (d / name / "narrative.html").write_text(narrative, encoding="utf-8")
        assemble(d / "graphs.json", d / "diffs.json", d / name / "narrative.html", f"{name.title()} sample", d / name / "review.html",
                 extra=("--mode", mode, "--spot-check", "0"))
    for name, narrative, mode in (("fixes", FIXES_NARRATIVE, "self"), ("fixes-review", FIXES_REVIEW_NARRATIVE, "review")):
        (d / name).mkdir()
        (d / name / "narrative.html").write_text(narrative, encoding="utf-8")
        assemble(d / "graphs.json", d / "diffs.json", d / name / "narrative.html", {"fixes": "Fixes sample", "fixes-review": "Fixes review sample"}[name], d / name / "review.html",
                 extra=("--mode", mode, "--spot-check", "0"))
    return {"page": str(large), "small": str(small), "spot": str(spot), "review": str(review_dir / "review.html"),
            "intent": str(d / "intent" / "review.html"), "claims": str(d / "claims" / "review.html")}


# ---------------------------------------------------------------------------------------------------------------------
# screens: one PR with a brief and before/after screenshots (assemble.py --screens). The images are small PNGs written here
# (bars of two colours, a different pair of colours for each side). "page" has three pairs (a desktop pair, a mobile pair with
# a note, a new screen with no before) after the brief's "What changes for users"; "plain" has a brief with no such list and a
# removed screen (no after); "stale" has a pair whose tip is not the PR's.

def png(width: int, height: int, one: tuple[int, int, int], two: tuple[int, int, int], bars: int = 8) -> bytes:
    """A valid PNG of horizontal bars alternating between two colours (a few hundred bytes)."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    rows = b"".join(b"\x00" + bytes((one if (y * bars // height) % 2 == 0 else two)) * width for y in range(height))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


SCREENS_NARRATIVE = """<header><h1>Screens sample</h1><p class="sub">One PR.</p></header>
<section id="brief" data-toc="Brief"><h2>Brief</h2>
  {users}
  <h3>Risks</h3><ol class="brief-risks"><li id="risk-1" class="sev-m"><span class="sev">Medium</span> <span class="who tag c-O">O</span> The welcome text is not translated <code>web/welcome.ts:1-2</code></li></ol>
  <h3>Decisions</h3><ol class="brief-decisions"><li><a href="#dec-1">Keep the welcome text?</a></li></ol></section>
<!-- review-map:graph -->
<section id="before-merging"><h2>Before merging</h2><h3>Decisions for you</h3>
  <ol class="decisions"><li id="dec-1"><span class="who tag c-O">O</span><p class="q">Keep the welcome text?</p><p class="rec none"><strong>No recommendation:</strong> taste.</p></li></ol></section>
"""
USERS = '<ul class="brief-users"><li>New users see a welcome screen.</li><li>Settings get a billing tab.</li></ul>'


def screens(d: Path) -> dict:
    repo = new_repo(d / "repo")
    commit(repo, {"README.md": "# x\n"}, "base")
    git(repo, "checkout", "-q", "-b", "feat/o")
    commit(repo, {"web/welcome.ts": "export const welcome = 'Hello';\nexport const next = 'Go';\n",
                  "web/settings.ts": "export const settings = ['profile', 'billing'];\n"}, "O")
    tip = git(repo, "rev-parse", "HEAD").strip()

    def write_set(folder: Path, pairs: list[dict]) -> Path:
        (folder / "screens").mkdir(parents=True)
        for name, size, colours in (("welcome-before", (640, 400), ((200, 120, 40), (240, 220, 200))), ("welcome-after", (640, 400), ((30, 120, 200), (200, 220, 240))),
                                    ("settings-before", (390, 780), ((90, 90, 120), (210, 210, 225))), ("settings-after", (390, 780), ((20, 150, 100), (200, 235, 220))),
                                    ("billing-after", (640, 400), ((150, 60, 160), (230, 210, 235))), ("old-before", (640, 400), ((160, 60, 60), (235, 205, 205)))):
            (folder / "screens" / f"{name}.png").write_bytes(png(*size, *colours))
        path = folder / "screens.json"
        path.write_text(json.dumps({"screens": pairs}, indent=1), encoding="utf-8")
        return path

    welcome = {"id": "welcome", "title": "First-run welcome", "pr": "O", "before": "screens/welcome-before.png", "after": "screens/welcome-after.png",
               "viewport": "desktop", "source": "preview", "tip": tip}
    settings = {"id": "settings", "title": "Settings on a phone", "pr": "O", "before": "screens/settings-before.png", "after": "screens/settings-after.png",
                "note": "The billing tab sits under Profile.", "viewport": "mobile", "source": "local", "tip": tip}
    billing = {"id": "billing", "title": "Billing tab", "pr": "O", "before": None, "after": "screens/billing-after.png", "viewport": "desktop", "source": "pr-body", "tip": tip}
    removed = {"id": "legacy", "title": "Legacy banner", "pr": "O", "before": "screens/old-before.png", "after": None, "tip": tip}
    out = {}
    for name, pairs, users in (("page", [welcome, settings, billing], USERS), ("plain", [welcome, removed], ""),
                               ("stale", [{**welcome, "tip": "1234567"}, settings], USERS)):
        folder = d / name
        folder.mkdir()
        screens_json = write_set(folder, pairs)
        out[name] = str(page(folder, repo, [("O", "main...feat/o", "O #7")], "Screens sample", narrative=SCREENS_NARRATIVE.format(users=users),
                             assemble_extra=("--screens", screens_json)))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# github: a colleague's two stacked PRs with their PR contexts (what pr_context.py writes: CI checks and review threads), built with
# assemble.py --mode review --context. A changes src/a.ts (lines 20 and 30 of 40); B deletes src/old.ts and adds src/c.ts. The threads
# on A's a.ts: T1 open on the new line 20 (two comments, the first with markup and an unsafe link in them), T2 resolved, T3 outdated,
# T4 open on the old line 20, T5 open on line 10, which the diff does not show; on B's old.ts T6 is open on the deleted file's line 2.
# A's CI has a failed, a cancelled, and a pending check; B's all passed. "since.html" is the same page after a posted review: A's a.ts
# changed since it, 2 commits.

GITHUB_NARRATIVE = """<header><h1>GitHub sample</h1></header>
<section id="brief" data-toc="Brief"><h2>Brief</h2><ul class="brief-users"><li>Items are paged.</li></ul>
  <h3>Risks</h3><ol class="brief-risks">
    <li id="risk-1" class="sev-h"><span class="sev">High</span> <span class="who tag c-A">A</span> Off by one in the page size <code>src/a.ts:20</code></li>
    <li id="risk-2" class="sev-m"><span class="sev">Medium</span> <span class="who tag c-B">B</span> The old helper is gone <code>src/c.ts:1</code></li></ol></section>
<!-- review-map:graph -->
<section id="before-merging" data-toc="Before merging"><h2>Before merging</h2>
  <h3>Author's choices</h3><ol class="decisions"><li id="dec-1"><span class="who tag c-A">A</span><p class="q">Page size 200?</p>
    <p class="rec" data-chosen="200"><strong>Author chose:</strong> 200.</p></li></ol>
  <h3>After merging</h3><ul class="after"><li>Nothing.</li></ul></section>
<footer>x</footer>
"""


def github_context(key: str, number: int, tip: str, checks: list[dict], threads: list[dict]) -> dict:
    return {"schema": 1, "key": key, "url": f"https://github.com/acme/items/pull/{number}", "owner": "acme", "repo": "items", "number": number,
            "title": f"PR {key}", "body": "", "author": "colleague", "baseRefName": "main", "headRefOid": tip, "issues": [], "checks": checks, "threads": threads}


def github_thread(thread_id: str, path: str, line: int | None, side: str, comments: list[tuple[str, str, str]], *, resolved: bool = False, outdated: bool = False) -> dict:
    return {"id": thread_id, "isResolved": resolved, "isOutdated": outdated, "path": path, "line": line, "startLine": None, "side": side,
            "comments": [{"author": a, "body": b, "url": u, "createdAt": "2026-11-02T10:00:00Z"} for a, b, u in comments]}


def github(d: Path) -> dict:
    repo = new_repo(d / "repo")
    lines = [f"export const a{i} = {i};\n" for i in range(1, 41)]
    commit(repo, {"README.md": "# x\n", "src/a.ts": "".join(lines), "src/old.ts": "".join(f"export const o{i} = {i};\n" for i in range(1, 11))}, "base")
    git(repo, "checkout", "-q", "-b", "feat/a")
    changed = "".join(lines).replace("a20 = 20", "a20 = 200")
    commit(repo, {"src/a.ts": changed}, "A: first")
    reviewed = git(repo, "rev-parse", "HEAD").strip()
    commit(repo, {"src/a.ts": changed.replace("a30 = 30", "a30 = 300")}, "A: second")
    tip_a = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "checkout", "-q", "-b", "feat/b")
    git(repo, "rm", "-q", "src/old.ts")
    commit(repo, {"src/c.ts": "export const c = 1;\n"}, "B")
    tip_b = git(repo, "rev-parse", "HEAD").strip()
    ok = {"workflow": "ci", "state": "passed", "conclusion": "success", "url": "https://ci.example.com/ok"}
    checks_a = [{"name": "build", **ok}, {"name": "lint", "workflow": "ci", "state": "failed", "conclusion": "failure", "url": "https://ci.example.com/lint"},
                {"name": "e2e", "workflow": "ci", "state": "failed", "conclusion": "cancelled", "url": "javascript:window.__pwn=1"},
                {"name": "slow", "workflow": "ci", "state": "pending", "conclusion": "", "url": ""}]
    link = "https://github.com/acme/items/pull/12#discussion_r"
    threads_a = [
        github_thread("T1", "src/a.ts", 20, "RIGHT", [(IMG.format("'author'"), IMG.format("'body'") + "\nWhy 200?", link + "1"), ("second", "Because.", "javascript:window.__pwn=2")]),
        github_thread("T2", "src/a.ts", 21, "RIGHT", [("c", "fixed", link + "2")], resolved=True),
        github_thread("T3", "src/a.ts", None, "RIGHT", [("c", "old code", link + "3")], outdated=True),
        github_thread("T4", "src/a.ts", 20, "LEFT", [("c", "Was 20 used elsewhere?", link + "4")]),
        github_thread("T5", "src/a.ts", 10, "RIGHT", [("c", "Not in the diff", link + "5")])]
    threads_b = [github_thread("T6", "src/old.ts", 2, "LEFT", [("c", "Gone for good?", link + "6")])]
    (d / "context-A.json").write_text(json.dumps(github_context("A", 12, tip_a, checks_a, threads_a)), encoding="utf-8")
    (d / "context-B.json").write_text(json.dumps(github_context("B", 13, tip_b, [{"name": "build", **ok}], threads_b)), encoding="utf-8")
    (d / "since-review.json").write_text(json.dumps({"A": {"sha": reviewed, "commits": 2, "files": ["src/a.ts"]}}), encoding="utf-8")
    out = page(d, repo, [("A", "main...feat/a", "A #12"), ("B", "feat/a...feat/b", "B #13")], "GitHub sample", narrative=GITHUB_NARRATIVE,
               assemble_extra=("--mode", "review", "--spot-check", "0", "--context", f"A={d / 'context-A.json'}", "--context", f"B={d / 'context-B.json'}"))
    since = d / "since.html"
    assemble(d / "graphs.json", d / "diffs.json", d / "narrative.html", "GitHub sample", since,
             extra=("--mode", "review", "--spot-check", "0", "--context", f"A={d / 'context-A.json'}", "--context", f"B={d / 'context-B.json'}",
                    "--since-review", d / "since-review.json"))
    single = d / "single.html"  # only A has a context: one button, no PR name on it
    assemble(d / "graphs.json", d / "diffs.json", d / "narrative.html", "GitHub sample", single, extra=("--mode", "review", "--spot-check", "0", "--context", f"A={d / 'context-A.json'}"))
    (d / "tips.json").write_text(json.dumps({"tipA": tip_a, "tipB": tip_b, "reviewed": reviewed}), encoding="utf-8")
    return {"page": str(out), "since": str(since), "single": str(single)}


def scenarios(d: Path) -> dict:
    """A scenario-first page with an old-line risk and a two-step user flow."""
    repo = new_repo(d / "repo")
    commit(repo, {"README.md": "# Upload\n",
                  "src/upload.ts": "export function upload(file: string) {\n  return file;\n}\n"}, "base")
    git(repo, "checkout", "-q", "-b", "feat/upload")
    commit(repo, {
        "src/upload.ts": "export function upload(files: string[]) {\n  if (files.length > 10) throw new Error('too many files');\n  return files;\n}\n",
        "src/upload.test.ts": "import { upload } from './upload';\ntest('upload', () => expect(upload(['a'])).toEqual(['a']));\n",
    }, "Allow a batch")
    out = page(d, repo, [("A", "main...feat/upload", "A #9")], "Batch uploads", narrative=SMALL_NARRATIVE)
    graph = json.loads((d / "graphs.json").read_text(encoding="utf-8"))
    nodes = {n["path"]: n for n in graph["prs"][0]["nodes"]}
    payload = {
        "overview": "Uploads now accept batches of files. The server validates the batch before returning it.",
        "stories": [{
            "title": "Batch upload", "summary": "A user selects more than one file and uploads them together.",
            "rows": [["Upload", "One file per request", "A batch in one request"]],
            "why": "One request keeps the selection together and gives the server a single place to validate the batch.",
            "steps": [
                {"label": "Select files", "title": "The caller sends a batch", "body": "The request accepts a list of files instead of requiring a separate upload for each one.",
                 "ref": "A:src/upload.ts", "line": 1},
                {"label": "Validate", "title": "The server applies the batch rule", "body": "Validation happens before the batch is returned to the caller.",
                 "ref": "A:src/upload.ts", "line": 2},
            ],
            "tests": ["A:src/upload.test.ts"],
        }],
        "review": [{
            "id": "risk-upload-size", "kind": "Risk", "level": "Medium", "title": "Large batches may use more memory",
            "body": "The new list can contain more files than the previous single-file request.",
            "ref": "A:src/upload.ts", "line": 2, "side": "old", "stories": [0],
            "type": "Technical", "when": "Before merge",
            "recommendation": "Add a maximum batch size and return a clear validation error.",
            "why": "A small explicit limit bounds memory use and makes oversize requests predictable.",
            "effort": "Low", "codeChange": "Add a limit to the request validation.",
            "verify": "Test a batch at the limit and one above it.",
            "alternatives": [{"action": "Keep the current behavior.", "tradeoff": "Preserves flexibility but leaves memory use unbounded.",
                              "verify": "Load test the largest expected batch."}],
        }],
        "verification": [{"pr": "A", "sha": "abc1234", "tests": "ran", "browser": "n/a",
                          "device": "n/a", "ci": "ran", "details": "Unit tests passed."}],
    }
    data = d / "scenarios.json"
    data.write_text(json.dumps(payload), encoding="utf-8")
    assemble(d / "graphs.json", d / "diffs.json", d / "narrative.html", "Batch uploads", out,
             extra=("--spot-check", "0", "--scenarios", data))
    return {"page": str(out)}


def guided(d: Path) -> dict:
    """Authored stack and colleague-review pages for the guided journey UI."""
    stack(d)
    # Give this fixture a five-layer UI PR without changing the general stack fixture
    # consumed by the existing graph-workspace suites.
    repo_stack = d / "repo"
    git(repo_stack, "checkout", "-q", "feat/c")
    commit(repo_stack, {"web/ui/empty-state.ts": "export const emptyState = 'No items';\n"}, "Add empty state copy")
    graph, diffs = d / "graphs.json", d / "diffs.json"
    script("build_graph.py", "--out", graph,
           "--pr", "A", repo_stack, "main...feat/a", "--name", "A", "A #101",
           "--pr", "B", repo_stack, "feat/a...feat/b", "--name", "B", "B #102",
           "--pr", "C", repo_stack, "feat/b...feat/c", "--name", "C", "C #103",
           "--overlay", d / "overlay.json", "--no-manifest")
    script("gen_diffs.py", "--graph", graph, "--out", diffs,
           "--pr", "A", repo_stack, "main...feat/a",
           "--pr", "B", repo_stack, "feat/a...feat/b",
           "--pr", "C", repo_stack, "feat/b...feat/c", "--strict", "--no-manifest")
    stack_data = {
        "overview": "A small catalog change adds a shared item contract, an API route, and a client view.",
        "journey": {"prs": {
            "A": {"short": "Item service", "group": "Browse items", "goal": "Return a consistent list of catalog items.",
                  "source": "Inferred from the diff", "evidence": "The service creates two typed items.",
                  "fit": "The controller and client consume this shared item list.",
                  "before": "Items had no shared list service.", "after": "The service returns typed items.",
                  "focus": ["Does every returned item follow the shared contract?"],
                  "layers": [{"label": "Typed item list", "file": "A:src/logic/item.service.ts", "detail": "Builds the list using the shared item contract."}],
                  "tests": ["A:src/logic/item.service.spec.ts"],
                  "examples": [
                      {"title": "Single item", "input": "A catalog has one item.", "before": "No shared list exists.", "after": "The service returns one typed item."},
                      {"title": "Empty catalog", "input": "A catalog has no items.", "before": "No defined list result.", "after": "The service can return an empty list."}]},
            "B": {"short": "Items API", "group": "Browse items", "goal": "Expose the item list through the API.", "source": "Inferred from the diff",
                  "evidence": "The controller calls the service and registers a route.", "before": "The API has no item list endpoint.", "after": "GET /items returns the service result.", "fit": "The web client can request the server route.",
                  "focus": ["Does the route return the service result?"],
                  "layers": [{"label": "HTTP handler", "file": "B:src/rest/item.controller.ts", "detail": "Returns items from the shared service."},
                             {"label": "Route", "file": "B:src/rest/routes.ts", "detail": "Makes the handler reachable at /items."}],
                  "tests": ["B:src/rest/item.controller.spec.ts"],
                  "examples": [{"title": "List request", "input": "A client requests GET /items.", "before": "No route handles the request.", "after": "The handler returns the service list."}]},
            "C": {"short": "Item list UI", "group": "Browse items", "goal": "Render server items in the web client.", "source": "Inferred from the diff", "fit": "The client consumes the endpoint introduced in the previous PR.",
                  "evidence": "The view calls the item hook and displays each name.", "before": "The web client has no item list view.", "after": "The view renders names returned by the API.", "focus": ["Does the view display every returned item?"],
                  "layers": [{"label": "List view", "file": "C:web/ui/ItemList.tsx", "detail": "Renders the returned item names."},
                             {"label": "Data hook", "file": "C:web/ui/useItems.ts", "detail": "Fetches the API list."},
                             {"label": "View test", "file": "C:web/ui/ItemList.test.tsx", "detail": "Covers the list view."},
                             {"label": "Catalog label", "file": "C:web/locales/en.json", "detail": "Names the catalog in the English locale."},
                             {"label": "Empty state", "file": "C:web/ui/empty-state.ts", "detail": "Provides copy when the catalog has no items."}],
                  "tests": ["C:web/ui/ItemList.test.tsx"],
                  "examples": [{"title": "Two items", "input": "The API returns Mug and Plate.", "before": "The page shows no catalog list.", "after": "The page displays Mug and Plate."}]}
        }},
        "stories": [{"title": "Browse catalog items", "short": "Browse items", "group": "Browse items",
                     "summary": "A customer opens the catalog and sees items from the server.",
                     "rows": [["Catalog list", "No shared list", "Typed server list in the web view"]],
                     "why": "A shared contract connects the service, API, and client.",
                     "steps": [
                         {"label": "Build list", "title": "The service returns typed items", "body": "The service builds the common item list.", "ref": "A:src/logic/item.service.ts", "line": 3},
                         {"label": "Serve list", "title": "The API exposes the service", "body": "The route returns the list to a client.", "ref": "B:src/rest/item.controller.ts", "line": 3},
                         {"label": "Render list", "title": "The client displays item names", "body": "The view renders data returned by the API.", "ref": "C:web/ui/ItemList.tsx", "line": 3}],
                     "tests": ["A:src/logic/item.service.spec.ts", "B:src/rest/item.controller.spec.ts", "C:web/ui/ItemList.test.tsx"],
                     "examples": [["A", 0]]}],
        "review": [{"id": "empty-list", "kind": "Risk", "level": "Medium", "title": "The client may not handle an empty list", "body": "The hook returns the API response without checking whether it contains an array.",
                    "ref": "C:web/ui/useItems.ts", "line": 1, "stories": [0],
                    "examples": [{"title": "Unexpected response", "input": "The endpoint returns null.", "result": "The view may fail when it tries to map the response.", "takeaway": "Confirm the API always returns an array or handle the empty response."}],
                    "type": "Technical", "when": "Before merge", "recommendation": "Handle an absent item list as an empty array.", "why": "The view expects an array with map.", "effort": "Small", "codeChange": "Default the response to an empty list.", "verify": "Test a null or empty response.",
                    "alternatives": [], "comment": "Could this handle a null response from the API?"}],
        "verification": []
    }
    source = d / "guided-scenarios.json"
    source.write_text(json.dumps(stack_data), encoding="utf-8")
    guided_page = d / "guided.html"
    assemble(d / "graphs.json", d / "diffs.json", d / "narrative.html", "Stack sample", guided_page,
             extra=("--spot-check", "0", "--scenarios", source))

    # A separate one-PR review page exercises colleague-review metadata and comment export.
    pd = d / "peer"
    repo = new_repo(pd / "repo")
    commit(repo, {"src/limit.ts": "export function allow(qty: number, stock: number) {\n  return qty > 0;\n}\n"}, "base")
    git(repo, "checkout", "-q", "-b", "feat/limit")
    commit(repo, {"src/limit.ts": "export function allow(qty: number, stock: number) {\n  return qty > 0 && qty <= stock;\n}\n",
                  "src/limit.test.ts": "import { allow } from './limit';\ntest('limit', () => expect(allow(1, 2)).toBe(true));\n"}, "Respect stock")
    page(pd, repo, [("P", "main...feat/limit", "P #42")], "Stock limit")
    peer_data = {
        "overview": "The change rejects checkout quantities above the available stock.",
        "journey": {"prs": {"P": {"short": "Stock limit", "group": "Checkout", "goal": "Reject orders above available stock.",
                                    "source": "Pull request description", "evidence": "The guard checks quantity against stock.", "fit": "The server guard protects checkout regardless of the client.",
                                    "before": "Any positive quantity was accepted.", "after": "Only quantities up to stock are accepted.", "focus": ["Does the boundary allow exactly the remaining stock?"],
                                    "layers": [{"label": "Quantity guard", "file": "P:src/limit.ts", "detail": "Bounds the accepted quantity."},
                                               {"label": "Regression test", "file": "P:src/limit.test.ts", "detail": "Exercises the checkout rule."}],
                                    "tests": ["P:src/limit.test.ts"],
                                    "examples": [{"title": "Within stock", "input": "A buyer orders 2 of 3 items.", "before": "The order is accepted.", "after": "The order remains accepted."}] }},
                    "peer": {"author": "sample-author", "repo": "example/shop", "base": "main", "head": "stock-limit",
                             "url": "https://example.com/pull/42", "status": "Open", "description": "Prevent orders above stock.",
                             "claims": [{"claim": "Excess quantities are rejected.", "status": "Verified", "evidence": "The guard compares quantity with stock.", "file": "P:src/limit.ts", "line": 2}],
                             "discussion": [], "recommendation": "Comment", "reason": "The boundary needs a clear response."}},
        "stories": [{"title": "Check stock", "summary": "A buyer cannot order above available stock.", "rows": [["Quantity", "Unbounded", "Limited to stock"]], "why": "The server enforces the limit.",
                     "steps": [{"label": "Validate", "title": "The server checks stock", "body": "The guard rejects quantities above available stock.", "ref": "P:src/limit.ts", "line": 2}], "tests": ["P:src/limit.test.ts"]}],
        "review": [{"id": "stock-boundary", "kind": "Decision", "level": "", "title": "Clarify the stock boundary", "body": "The patch does not state how a rejected quantity is presented.",
                    "ref": "P:src/limit.ts", "line": 2, "side": "new", "stories": [0], "type": "Product", "when": "Before merge", "recommendation": "Define the client message for rejected quantities.", "why": "Product behavior for the rejection response is not specified.", "effort": "Small", "codeChange": "Add the agreed rejection message to the client.", "verify": "Confirm the expected client response.", "alternatives": [],
                    "comment": "Could the response explain how many items are available?", "examples": [{"title": "Over stock", "input": "A buyer requests 4 while 3 are available.", "result": "The order is rejected without explaining the limit.", "takeaway": "Confirm the response the buyer should see."}]}]
    }
    peer_source = pd / "peer-scenarios.json"
    peer_source.write_text(json.dumps(peer_data), encoding="utf-8")
    peer_page = pd / "peer.html"
    assemble(pd / "graphs.json", pd / "diffs.json", pd / "narrative.html", "Stock limit", peer_page,
             extra=("--mode", "review", "--spot-check", "0", "--scenarios", peer_source))
    self_data = json.loads(json.dumps(peer_data))
    del self_data["journey"]["peer"]
    self_source = pd / "self-scenarios.json"
    self_source.write_text(json.dumps(self_data), encoding="utf-8")
    self_page = d / "single-self.html"
    assemble(pd / "graphs.json", pd / "diffs.json", pd / "narrative.html", "Stock limit", self_page,
             extra=("--spot-check", "0", "--scenarios", self_source))
    # Place the peer page beside the stack fixture for the suite's stable URL layout.
    shutil.copy2(peer_page, d / "peer.html")

    # Exercise v2 alongside legacy pages using the same real Git ranges.
    for folder, source_data, name, mode in [
            (d, stack_data, "stack-v2", "self"), (pd, peer_data, "peer-v2", "review"),
            (pd, self_data, "single-v2", "self")]:
        graph_prs = json.loads((folder / "graphs.json").read_text())["prs"]
        last = len(source_data["stories"][0]["steps"]) - 1
        config = {
            "revisions": {p["key"]: p["base"] + ".." + p["tip"] for p in graph_prs},
            "checks": [{"story": 0, "step": last, "status": "unverified",
                        "rule": "Boundary remains visible", "expected": "The boundary stays visible.",
                        "method": "Browser", "evidence": "No browser run recorded.", "next": "Run browser check."},
                       {"story": 0, "step": 0, "status": "passed", "rule": "Valid input works", "expected": "Valid input is accepted.",
                        "method": "Unit test", "command": "npm test -- valid", "before": "No test", "after": "Passed", "evidence": "Valid input passed."},
                       {"story": 0, "step": last, "status": "failed", "rule": "Retry is safe",
                        "method": "Integration test", "command": "npm test -- retry", "before": "Single result", "after": "Duplicates", "evidence": "Retry produced duplicates.",
                        "findingId": source_data["review"][0]["id"]}],
            "cases": [{"story": 0, "input": "Retry </script>", "before": "Absent",
                       "after": "Repeated", "steps": [last, last]}],
            "release": {"flag": "feature", "rules": [
                {"story": 0, "step": last, "enabled": True, "absent": [graph_prs[0]["key"]],
                 "level": "block", "reason": "Required API is missing."}]},
        }
        source_data["review"][0]["evidenceMethod"] = "Integration test"
        source_data["review"][0]["evidenceDetail"] = "Retry produced duplicates."
        anchor = source_data["stories"][0]["steps"][last]
        config["assessment"] = {
            "revisions": config["revisions"], "scope": "Boundary </script>",
            "complexity": [{"ref": anchor["ref"], "line": anchor["line"], "side": anchor.get("side", "new"),
                            "action": "keep", "title": "Shared rule", "requirement": "Check access",
                            "cost": "One call", "alternative": "Inline", "tradeoff": "Duplicate checks"}],
            "independent": {"status": "unavailable", "coverage": "Fixture only", "findingIds": []},
        }
        source_data["journey"]["v2"] = config
        model = d / (name + ".json")
        model.write_text(json.dumps(source_data), encoding="utf-8")
        graph_path = folder / "graphs.json"
        if name == "stack-v2":
            # Reading priority alone must not create or promote a risk.
            graph_data = json.loads(graph_path.read_text())
            for pr in graph_data["prs"]:
                pr["nodes"][0]["attention"] = "risky"
            graph_path = d / "stack-v2-graph.json"
            graph_path.write_text(json.dumps(graph_data), encoding="utf-8")
        assemble(graph_path, folder / "diffs.json", folder / "narrative.html",
                 name, d / (name + ".html"), extra=("--mode", mode, "--scenarios", model))
        if name in ("stack-v2", "peer-v2", "single-v2"):
            reader_data = json.loads(json.dumps(source_data))
            reader_data["review"][0]["alternatives"] = [{
                "action": "Validate the response in the client.",
                "tradeoff": "The client owns another boundary check.",
                "verify": "Exercise the null response in the client.",
            }]
            reader_data["review"][0]["reviewGuide"] = {
                "question": "Can the boundary be checked on the actual client?",
                "request": "Check the boundary before returning the result.",
                "steps": ["Open the test client.", "Submit the boundary input."],
                "expected": "The boundary is accepted once.",
                "status": "The code was reviewed. The client was not run.",
                "alternativeRequests": ["Keep the current behavior and measure the boundary."
                                        for _ in reader_data["review"][0].get("alternatives", [])],
            }
            plan = {
                "surface": "Mobile app", "setup": "Use a disposable test account.",
                "steps": ["Open the editor.", "Save and reopen the task."],
                "expected": "The saved boundary remains visible.",
                "evidence": "Capture a redacted screen recording.",
                "limit": "The mobile save has not been exercised.",
            }
            reader_data["review"][0]["verificationPlan"] = dict(plan)
            if name == "stack-v2":
                # Two comments in one file and a third on another PR exercise
                # grouping without introducing additional verification claims.
                sibling = dict(reader_data["review"][0], id="empty-list-sibling",
                               title="Check repeated client responses")
                sibling.pop("verificationPlan")
                other = dict(sibling, id="service-boundary", title="Check the service boundary",
                             ref="A:src/logic/item.service.ts", line=3)
                reader_data["review"].extend([sibling, other])
            reader_checks = reader_data["journey"]["v2"]["checks"]
            reader_checks[0]["findingId"] = reader_data["review"][0]["id"]
            reader_checks[0]["verificationPlan"] = dict(plan, surface="Web and mobile")
            reader_checks.append({"story": 0, "step": 0, "status": "unverified",
                                  "rule": "Keyboard navigation works", "evidence": "Keyboard use is untested.",
                                  "verificationPlan": dict(plan, surface="Browser and policy review",
                                                           expected="Keyboard focus stays visible.")})
            reader_cases = reader_data["journey"]["v2"]["cases"]
            reader_cases.append(dict(reader_cases[0], input="A second example", before="Before retry", after="After retry"))
            reader_data["journey"]["v2"]["reader"] = {
                "relations": ([{"kind": "dependency", "from": "A", "to": "B", "reason": "The API consumes the shared item service."},
                               {"kind": "dependency", "from": "B", "to": "C", "reason": "The client consumes the API route."},
                               {"kind": "dependency", "from": "A", "to": "C", "reason": "The client imports the shared item contract."}]
                              if name == "stack-v2" else []),
                "chapters": [{"story": 0, "pr": "A" if name == "stack-v2" else "P",
                              "context": "A customer is working with a catalog.",
                              "problem": "The previous flow lacks a shared rule.",
                              "change": "The server now applies the rule.",
                              "exampleTitle": "A concrete example", "takeaway": "The result follows the shared rule.",
                              "primary": 0, "steps": list(range(last + 1)),
                              "findingId": source_data["review"][0]["id"]}],
            }
            reader_model = d / (name + "-reader.json")
            reader_model.write_text(json.dumps(reader_data), encoding="utf-8")
            assemble(graph_path, folder / "diffs.json", folder / "narrative.html",
                     name + "-reader", d / (name + "-reader.html"),
                     extra=("--mode", mode, "--scenarios", reader_model))
            if name == "single-v2":
                # The same report identity with only the authored guide changed
                # must require another review of previously selected comments.
                revised = json.loads(json.dumps(reader_data))
                revised["review"][0]["reviewGuide"]["question"] = "Can the new boundary be checked?"
                revised["review"][0]["reviewGuide"]["request"] = "Check the revised boundary."
                revised_model = d / "revised-guide.json"
                revised_model.write_text(json.dumps(revised), encoding="utf-8")
                assemble(graph_path, folder / "diffs.json", folder / "narrative.html",
                         name + "-reader", d / "revised-guide.html",
                         extra=("--mode", mode, "--scenarios", revised_model))
                legacy = json.loads(json.dumps(reader_data))
                legacy["review"][0].pop("reviewGuide", None)
                legacy["review"][0].pop("verificationPlan", None)
                for check in legacy["journey"]["v2"]["checks"]:
                    check.pop("verificationPlan", None)
                legacy_model = d / "legacy-reader.json"
                legacy_model.write_text(json.dumps(legacy), encoding="utf-8")
                assemble(graph_path, folder / "diffs.json", folder / "narrative.html",
                         "Legacy reader", d / "legacy-reader.html",
                         extra=("--mode", mode, "--scenarios", legacy_model))
            if name == "stack-v2":
                # The same PRs as independent changes, each with its own local story.
                independent = json.loads(json.dumps(reader_data))
                v2 = independent["journey"]["v2"]
                original = independent["stories"][0]
                split = []
                chapters = []
                for idx, key in enumerate(("A", "B", "C")):
                    story = dict(original)
                    story["title"] = f"Read {key} independently"
                    story["steps"] = [s for s in original["steps"] if s["ref"].startswith(key + ":")]
                    story["tests"] = [t for t in original["tests"] if t.startswith(key + ":")]
                    story.pop("examples", None)
                    split.append(story)
                    chapter = dict(v2["reader"]["chapters"][0], story=idx, pr=key, steps=list(range(len(story["steps"]))))
                    if key != "C":
                        chapter.pop("findingId", None)
                    chapters.append(chapter)
                independent["stories"] = split
                for finding in independent["review"]:
                    finding["stories"] = [("A", "B", "C").index(finding["ref"].split(":", 1)[0])]
                v2["reader"] = {"relations": [], "chapters": chapters}
                v2["cases"] = [dict(c, story=i, steps=[0]) for i in range(3) for c in v2["cases"]]
                v2["checks"] = [dict(c, story=2, step=0) for c in v2["checks"]]
                v2["release"]["rules"][0].update(story=2, step=0)
                independent_model = d / "independent-reader.json"
                independent_model.write_text(json.dumps(independent), encoding="utf-8")
                independent_graph = json.loads(graph_path.read_text())
                independent_graph["crossEdges"] = []
                independent_graph_path = d / "independent-graph.json"
                independent_graph_path.write_text(json.dumps(independent_graph), encoding="utf-8")
                assemble(independent_graph_path, folder / "diffs.json", folder / "narrative.html",
                         "Independent reader", d / "independent-reader.html",
                         extra=("--mode", mode, "--scenarios", independent_model))


    return {"page": str(guided_page), "peer": str(d / "peer.html"), "singleSelf": str(self_page)}


FIXTURES = {"stack": stack, "big": big, "hub": hub, "sfc": sfc, "addon": addon, "sec": sec, "plan": plan, "theme": theme, "brief": brief, "screens": screens,
            "scenarios": scenarios, "guided": guided,
            "github": github}


def main(argv: list[str]) -> None:
    if len(argv) < 2 or argv[0] not in ("build", "demo-v1", "demo-move", "demo-rebuild"):
        raise SystemExit(__doc__)
    cmd, target = argv[0], Path(argv[1]).resolve()
    if cmd == "build":
        target.mkdir(parents=True, exist_ok=True)
        pages = {}
        for name in (argv[2:] or FIXTURES):
            d = target / name
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True)
            pages[name] = FIXTURES[name](d)
        print(json.dumps(pages))
    elif cmd == "demo-v1":
        print(json.dumps(demo_v1(target)))
    elif cmd == "demo-move":
        print(json.dumps(demo_move(target)))
    else:
        print(json.dumps(demo_rebuild(target, Path(argv[2]).resolve() if len(argv) > 2 else None)))


if __name__ == "__main__":
    main(sys.argv[1:])
