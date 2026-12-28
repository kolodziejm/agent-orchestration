"""Resolve authored scenario references against the current, embedded PR diffs."""

import base64
import re


_HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*")


def _changes(diff):
    """Only added or removed lines can anchor a walkthrough, never hunk context."""
    old = new = None
    for line in diff.split("\n"):
        header = _HUNK.match(line)
        if header:
            old, new = map(int, header.groups())
        elif old is not None and line.startswith("-"):
            yield "old", old
            old += 1
        elif new is not None and line.startswith("+"):
            yield "new", new
            new += 1
        elif old is not None and line.startswith(" "):
            old += 1
            new += 1


def _array(value, where, required=False):
    if not isinstance(value, list) or (required and not value):
        raise ValueError(f"{where} must be a {'nonempty ' if required else ''}list")
    return value


def _text(value, where):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where} must be a nonempty string")
    return value


def _fields(item, where, names):
    if not isinstance(item, dict):
        raise ValueError(f"{where} must be an object")
    return {k: _text(item.get(k), f"{where}.{k}") for k in names.split()}


def _choice(item, where, field, choices):
    value = item.get(field)
    if value not in choices:
        raise ValueError(f"{where}.{field} must be one of {choices}")
    return value


def _shape(item, where, allowed):
    if not isinstance(item, dict) or set(item) - set(allowed.split()):
        raise ValueError(f"{where} must be an object with only these fields: {allowed}")


def _strings(value, where):
    return [_text(s, f"{where}[{i}]") for i, s in enumerate(_array(value, where, required=True))]


def _verification_plan(value, where):
    _shape(value, where, "surface setup steps expected evidence limit")
    result = _fields(value, where, "surface setup expected evidence limit")
    result["steps"] = _strings(value.get("steps"), where + ".steps")
    return result


def _review_guide(value, where, alternatives):
    _shape(value, where, "question request steps expected status alternativeRequests timeline")
    result = _fields(value, where, "question request expected status")
    result["steps"] = _strings(value.get("steps"), where + ".steps")
    options = _array(value.get("alternativeRequests"), where + ".alternativeRequests")
    if len(options) != len(alternatives):
        raise ValueError(f"{where}.alternativeRequests must match alternatives")
    result["alternativeRequests"] = [_text(s, f"{where}.alternativeRequests[{i}]") for i, s in enumerate(options)]
    if "timeline" in value:
        rows = _array(value["timeline"], where + ".timeline")
        if len(rows) != 2:
            raise ValueError(f"{where}.timeline needs two ranges")
        result["timeline"] = []
        for i, row in enumerate(rows):
            loc = f"{where}.timeline[{i}]"
            _shape(row, loc, "label start end span")
            fields = _fields(row, loc, "label start end")
            span = row.get("span")
            if type(span) is not int or not 1 <= span <= 36500:
                raise ValueError(f"{loc}.span must be an integer from 1 to 36500")
            result["timeline"].append(dict(fields, span=span))
        if result["timeline"][0]["end"] != result["timeline"][1]["end"]:
            raise ValueError(f"{where}.timeline ranges must share an end")
    return result


class _References:
    def __init__(self, graph, diffs):
        self.files = {}
        self.lines = {}
        for pr in graph["prs"]:
            for node in pr.get("nodes", []):
                node_id = _text(node.get("id"), "graph node ID")
                for index, file in enumerate(diffs.get(node_id, [])):
                    path = _text(file.get("path"), f"{node_id} diff path")
                    key = f"{pr['key']}:{path}"
                    if key in self.files:
                        raise ValueError(f"ambiguous scenario reference {key}")
                    self.files[key] = (node_id, index, file.get("diff") or "")

    def resolve(self, ref, where, anchor=None):
        _text(ref, f"{where}.ref")
        if ref not in self.files:
            raise ValueError(f"{where}: no diff for {ref}. Check the PR key and file path.")
        node, index, diff = self.files[ref]
        result = {"ref": ref, "node": node, "index": index}
        if anchor is not None:
            side, line = anchor.get("side", "new"), anchor.get("line")
            if side not in ("new", "old") or type(line) is not int or line < 1:
                raise ValueError(f"{where} requires a positive line number and side new or old")
            if ref not in self.lines:
                self.lines[ref] = set(_changes(diff))
            if (side, line) not in self.lines[ref]:
                raise ValueError(f"{where}: {ref}:{line} is not a changed {side} line. "
                                 "Recheck the scenario against the current diff.")
            result.update(side=side, line=line)
        return result


def _story(item, where, refs):
    out = _fields(item, where, "title summary why")
    rows = _array(item.get("rows"), f"{where}.rows", required=True)
    for i, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError(f"{where}.rows[{i}] needs [area, before, after]")
        for cell in row:
            _text(cell, f"{where}.rows[{i}]")
    steps = []
    for i, step in enumerate(_array(item.get("steps"), f"{where}.steps", required=True)):
        loc = f"{where}.steps[{i}]"
        fields = _fields(step, loc, "label title body")
        fields.update(refs.resolve(step.get("ref"), loc, step))
        steps.append(fields)
    tests = [refs.resolve(ref, f"{where}.tests[{i}]")
             for i, ref in enumerate(_array(item.get("tests", []), f"{where}.tests"))]
    result = dict(out, rows=rows, steps=steps, tests=tests)
    if "group" in item:
        result["group"] = _text(item["group"], f"{where}.group")
    if "short" in item:
        result["short"] = _text(item["short"], f"{where}.short")
    if "examples" in item:
        result["examples"] = item["examples"]
    return result


def _review(item, where, refs, count):
    out = _fields(item, where, "id title body why effort codeChange verify")
    if not _ID.fullmatch(out["id"]):
        raise ValueError(f"{where}.id must be a stable alphanumeric ID, with optional . _ -")
    out.update(refs.resolve(item.get("ref"), where, item))
    out["kind"] = _choice(item, where, "kind", ("Risk", "Decision"))
    levels = ("High", "Medium", "Low") if out["kind"] == "Risk" else ("",)
    out["level"] = _choice(item, where, "level", levels)
    out["type"] = _choice(item, where, "type", ("Technical", "Product", "Insufficient evidence"))
    out["when"] = _choice(item, where, "when",
                          ("Before merge", "Before deployment", "Before rollout", "Follow-up"))
    stories = _array(item.get("stories"), f"{where}.stories")
    if any(type(n) is not int or not 0 <= n < count for n in stories):
        raise ValueError(f"{where}.stories must contain zero-based scenario indices")
    out["stories"] = stories
    if out["type"] == "Insufficient evidence":
        if item.get("recommendation") != "":
            raise ValueError(f"{where}.recommendation must be empty without evidence")
        out["recommendation"] = ""
    else:
        out["recommendation"] = _text(item.get("recommendation"), f"{where}.recommendation")
    options = _array(item.get("alternatives", []), f"{where}.alternatives")
    out["alternatives"] = [_fields(a, f"{where}.alternatives[{i}]", "action tradeoff verify")
                           for i, a in enumerate(options)]
    if "reviewGuide" in item:
        out["reviewGuide"] = _review_guide(item["reviewGuide"], where + ".reviewGuide", options)
    if "verificationPlan" in item:
        out["verificationPlan"] = _verification_plan(item["verificationPlan"], where + ".verificationPlan")
    actions = [out["recommendation"]] + [a["action"] for a in out["alternatives"]]
    if len({" ".join(a.split()).casefold() for a in actions}) != len(actions):
        raise ValueError(f"{where} repeats an action")
    if "comment" in item:
        out["comment"] = _text(item["comment"], f"{where}.comment")
    for field in ("evidenceMethod", "evidenceDetail", "context"):
        if field in item:
            out[field] = _text(item[field], f"{where}.{field}")
    if "examples" in item:
        out["examples"] = item["examples"]
    return out


def _examples(value, where, fields):
    result = []
    for i, item in enumerate(_array(value, where)):
        result.append(_fields(item, f"{where}[{i}]", fields))
    return result



def validate_image(image, where):
    if not isinstance(image, str) or len(image) > 2_800_000:
        raise ValueError(f"{where}: expected a base64 PNG up to 2 MB")
    try:
        binary = base64.b64decode(image, validate=True)
    except ValueError as exc:
        raise ValueError(f"{where}: invalid base64") from exc
    if (len(binary) > 2_000_000 or not binary.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR")
            or not binary.endswith(b"IEND\xaeB`\x82") or not all(
                0 < int.from_bytes(binary[i:i+4], "big") <= 8192 for i in (16, 20))):
        raise ValueError(f"{where}: invalid or oversized PNG")


def _v2(raw, graph, stories, refs, review):
    """Finite examples and release predicates only. No authored code runs in the viewer."""
    def shape(obj, where, allowed):
        if not isinstance(obj, dict) or set(obj) - set(allowed.split()):
            raise ValueError(f"{where} must be an object with only these fields: {allowed}")

    def index(n, size, where):
        if type(n) is not int or not 0 <= n < size:
            raise ValueError(f"{where} must be an in-range zero-based index")
        return n

    def anchor(row, where):
        story = index(row.get("story"), len(stories), where + ".story")
        step = index(row.get("step"), len(stories[story]["steps"]), where + ".step")
        return {"story": story, "step": step}

    shape(raw, "journey.v2", "revisions checks cases release assessment reader")
    keys = {pr["key"] for pr in graph["prs"]}
    revisions = raw.get("revisions")
    if not isinstance(revisions, dict) or set(revisions) != keys:
        raise ValueError("journey.v2.revisions needs every graph PR key exactly once")
    for key, rev in revisions.items():
        if not isinstance(rev, str) or not re.fullmatch(r"[a-f0-9]{4,64}\.\.[a-f0-9]{4,64}", rev):
            raise ValueError(f"journey.v2.revisions.{key} needs base..tip commit IDs from graphs.json")

    checks = []
    for i, row in enumerate(_array(raw.get("checks"), "journey.v2.checks", required=True)):
        where = f"journey.v2.checks[{i}]"
        shape(row, where, "story step rule status evidence command before after capture findingId method next expected verificationPlan")
        item = _fields(row, where, "rule evidence")
        item.update(anchor(row, where))
        for field in ("findingId", "method", "next", "expected"):
            if field in row:
                item[field] = _text(row[field], f"{where}.{field}")
        if "findingId" in item and item["findingId"] not in {f["id"] for f in review}:
            raise ValueError(f"{where}.findingId must refer to an existing review ID")
        status = _choice(row, where, "status", ("passed", "failed", "unverified"))
        if "verificationPlan" in row:
            if status != "unverified":
                raise ValueError(f"{where}.verificationPlan requires an unverified check")
            item["verificationPlan"] = _verification_plan(row["verificationPlan"], where + ".verificationPlan")
        if status != "unverified":
            item.update(_fields(row, where, "command before after"))
        elif any(k in row for k in ("command", "before", "after")):
            raise ValueError(f"{where}: put hypothetical results in cases, not unverified checks")
        if "capture" in row:
            capture = row["capture"]
            shape(capture, where + ".capture", "pr base tip kind prior current images")
            record = _fields(capture, where + ".capture", "pr base tip kind prior current")
            key = record["pr"]
            if key not in keys or not stories[item["story"]]["steps"][item["step"]]["ref"].startswith(key + ":"):
                raise ValueError(f"{where}.capture must match the anchored PR")
            for name, short in zip(("base", "tip"), revisions[key].split("..")):
                sha = record[name]
                if not re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", sha) or not sha.startswith(short):
                    raise ValueError(f"{where}.capture does not match the pinned {name}")
            _choice(record, where, "kind", ("test", "api", "database", "browser", "reproduction"))
            _choice(record, where, "prior", ("passed", "failed", "absent"))
            if record["current"] != status or status == "unverified":
                raise ValueError(f"{where}.capture requires two observations and an explicit outcome")
            if "images" in capture:
                images = _array(capture["images"], where + ".images")
                if len(images) != 2:
                    raise ValueError(f"{where}.capture needs a pair of PNGs")
                for image in images:
                    validate_image(image, where)
                record["images"] = images
            item["capture"] = record
        checks.append(dict(item, status=status))

    cases = []
    for i, row in enumerate(_array(raw.get("cases", []), "journey.v2.cases")):
        where = f"journey.v2.cases[{i}]"
        shape(row, where, "story input before after steps")
        item = _fields(row, where, "input before after")
        story = index(row.get("story"), len(stories), where + ".story")
        steps = [index(n, len(stories[story]["steps"]), where + ".steps")
                 for n in _array(row.get("steps"), where + ".steps", required=True)]
        cases.append(dict(item, story=story, steps=steps))

    result = dict(revisions=revisions, checks=checks, cases=cases)
    if "reader" in raw:
        reader = raw["reader"]
        shape(reader, "journey.v2.reader", "relations chapters")
        node_pr = {node["id"]: pr["key"] for pr in graph["prs"] for node in pr.get("nodes", [])}
        edges = {(node_pr.get(e.get("from")), node_pr.get(e.get("to")))
                 for e in graph.get("crossEdges", [])}
        prerequisites = {(b, a) for a, b in edges if a and b and a != b}
        relations = []
        connected = {key: set() for key in keys}
        seen_relations = set()
        related_pairs = set()
        for i, rel in enumerate(_array(reader.get("relations"), "journey.v2.reader.relations")):
            loc = f"journey.v2.reader.relations[{i}]"
            shape(rel, loc, "kind from to reason")
            item = _fields(rel, loc, "from to reason")
            kind = _choice(rel, loc, "kind", ("dependency", "feature", "conflict"))
            a, b = item["from"], item["to"]
            if a not in keys or b not in keys or a == b:
                raise ValueError(f"{loc}: relation needs two distinct existing PR keys")
            pair = (kind, a, b) if kind == "dependency" else (kind, *sorted((a, b)))
            if pair in seen_relations:
                raise ValueError(f"{loc}: duplicate relation")
            seen_relations.add(pair)
            if kind == "dependency" and (a, b) not in prerequisites:
                raise ValueError(f"{loc}: dependency needs a graph edge from {b} to prerequisite {a}")
            connected[a].add(b)
            connected[b].add(a)
            related_pairs.add(frozenset((a, b)))
            relations.append(dict(item, kind=kind))
        for a, b in edges:
            if a and b and a != b and frozenset((a, b)) not in related_pairs:
                raise ValueError(f"journey.v2.reader.relations must explain graph edge {a} → {b}")

        def owners_connected(owners):
            if not owners:
                return True
            reached = {next(iter(owners))}
            while True:
                expanded = reached | {n for k in reached for n in connected[k] if n in owners}
                if expanded == reached:
                    return reached == owners
                reached = expanded

        def step_owner(story, step):
            return stories[story]["steps"][step]["ref"].split(":", 1)[0]

        for i, story in enumerate(stories):
            owners = {step_owner(i, n) for n in range(len(story["steps"]))}
            if not owners_connected(owners):
                raise ValueError(f"stories[{i}]: mixed PR steps need a declared relationship")
        chapters = []
        seen_stories, covered = set(), set()
        for i, chapter in enumerate(_array(reader.get("chapters"), "journey.v2.reader.chapters", required=True)):
            loc = f"journey.v2.reader.chapters[{i}]"
            shape(chapter, loc, "story pr context problem change exampleTitle takeaway primary steps headers exampleIntro findingId diagram problemTitle changeTitle timeline findingComparison")
            item = _fields(chapter, loc, "pr context problem change exampleTitle takeaway")
            story = index(chapter.get("story"), len(stories), loc + ".story")
            if story in seen_stories:
                raise ValueError(f"{loc}: duplicate story")
            seen_stories.add(story)
            steps = [index(n, len(stories[story]["steps"]), loc + ".steps")
                     for n in _array(chapter.get("steps"), loc + ".steps", required=True)]
            if len(set(steps)) != len(steps):
                raise ValueError(f"{loc}: duplicate steps")
            owners = {step_owner(story, n) for n in steps}
            if item["pr"] not in owners:
                raise ValueError(f"{loc}: PR must own a selected step")
            covered.update(owners)
            cases_for_story = [c for c in cases if c["story"] == story]
            primary = index(chapter.get("primary"), len(cases_for_story), loc + ".primary")
            for field in ("exampleIntro", "problemTitle", "changeTitle", "findingId"):
                if field in chapter:
                    item[field] = _text(chapter[field], f"{loc}.{field}")
            if "findingId" in item and item["findingId"] not in {f["id"] for f in review}:
                raise ValueError(f"{loc}.findingId must refer to an existing review ID")
            if "findingId" in item:
                finding = next(f for f in review if f["id"] == item["findingId"])
                if finding["stories"]:
                    if story not in finding["stories"]:
                        raise ValueError(f"{loc}.findingId does not belong to this story")
                elif finding["ref"].split(":", 1)[0] not in owners:
                    raise ValueError(f"{loc}.findingId must anchor to a selected PR")
            if "findingComparison" in chapter:
                if "findingId" not in item:
                    raise ValueError(f"{loc}.findingComparison requires findingId")
                rows = _array(chapter["findingComparison"], loc + ".findingComparison")
                if not 2 <= len(rows) <= 4:
                    raise ValueError(f"{loc}.findingComparison needs 2 to 4 rows")
                item["findingComparison"] = []
                for n, row in enumerate(rows):
                    pos = f"{loc}.findingComparison[{n}]"
                    shape(row, pos, "label detail")
                    item["findingComparison"].append(_fields(row, pos, "label detail"))
            for field in ("headers", "diagram"):
                if field in chapter:
                    item[field] = [_text(s, f"{loc}.{field}") for s in _array(chapter[field], f"{loc}.{field}", required=True)]
            if "headers" in item and len(item["headers"]) != 3:
                raise ValueError(f"{loc}.headers needs three labels")
            if "timeline" in chapter:
                timeline = _array(chapter["timeline"], loc + ".timeline")
                if len(timeline) != 2:
                    raise ValueError(f"{loc}.timeline needs two ranges")
                item["timeline"] = []
                for n, entry in enumerate(timeline):
                    pos = f"{loc}.timeline[{n}]"
                    shape(entry, pos, "label start end span")
                    line = _fields(entry, pos, "label start end")
                    span = entry.get("span")
                    if type(span) is not int or not 1 <= span <= 36500:
                        raise ValueError(f"{pos}.span must be an integer from 1 to 36500")
                    item["timeline"].append(dict(line, span=span))
            chapters.append(dict(item, story=story, primary=primary, steps=steps))
        if seen_stories != set(range(len(stories))):
            raise ValueError("journey.v2.reader.chapters must cover every story once")
        if covered != keys:
            raise ValueError("journey.v2.reader.chapters must cover every PR through selected steps")
        result["reader"] = dict(relations=relations, chapters=chapters)
    if "assessment" in raw:
        audit = raw["assessment"]
        where = "journey.v2.assessment"
        shape(audit, where, "revisions scope complexity independent")
        if audit.get("revisions") != revisions:
            raise ValueError(f"{where}: re-review the new revisions before updating the assessment")
        decisions = []
        for i, decision in enumerate(_array(audit.get("complexity"), where + ".complexity")):
            loc = f"{where}.complexity[{i}]"
            shape(decision, loc, "ref side line action title requirement cost alternative tradeoff")
            item = _fields(decision, loc, "title requirement cost alternative tradeoff")
            item["action"] = _choice(decision, loc, "action", ("keep", "simplify", "remove"))
            anchor_ref = refs.resolve(decision.get("ref"), loc, decision)
            decisions.append(dict(item, **{k: anchor_ref[k] for k in ("ref", "side", "line")}))
        independent = audit.get("independent")
        shape(independent, where, "status reviewer coverage findingIds")
        status = _choice(independent, where, "status", ("complete", "partial", "unavailable"))
        summary = _fields(independent, where, "coverage")
        ids = _array(independent.get("findingIds"), where + ".findingIds")
        known = {f["id"] for f in review}
        if any(not isinstance(i, str) or i not in known for i in ids) or len(set(ids)) != len(ids):
            raise ValueError(f"{where}: independent findings need unique existing review IDs")
        if status != "unavailable":
            summary["reviewer"] = _text(independent.get("reviewer"), where + ".reviewer")
        elif ids or "reviewer" in independent:
            raise ValueError(f"{where}: unavailable review cannot claim findings or a reviewer")
        result["assessment"] = dict(revisions=revisions, scope=_text(audit.get("scope"), where + ".scope"),
                                    complexity=decisions, independent=dict(summary, status=status, findingIds=ids))
    if "release" in raw:
        release = raw["release"]
        shape(release, "journey.v2.release", "flag rules")
        rules = []
        if "flag" in release:
            _text(release["flag"], "journey.v2.release.flag")
        for i, row in enumerate(_array(release.get("rules"), "journey.v2.release.rules", required=True)):
            where = f"journey.v2.release.rules[{i}]"
            shape(row, where, "story step present absent enabled level reason")
            item = _fields(row, where, "reason")
            item.update(anchor(row, where))
            item["level"] = _choice(row, where, "level", ("block", "check"))
            for k in ("present", "absent"):
                ids = _array(row.get(k, []), where + "." + k)
                if any(not isinstance(x, str) or x not in keys for x in ids) or len(set(ids)) != len(ids):
                    raise ValueError(f"{where}.{k} needs distinct PR keys from this graph")
                item[k] = ids
            if set(item["present"]) & set(item["absent"]):
                raise ValueError(f"{where}: the same PR cannot be both present and absent")
            if "enabled" in row:
                if type(row["enabled"]) is not bool or "flag" not in release:
                    raise ValueError(f"{where}.enabled requires a boolean and a named release.flag")
                item["enabled"] = row["enabled"]
            if not (item["present"] or item["absent"] or "enabled" in item):
                raise ValueError(f"{where}: specify a deployment condition")
            rules.append(item)
        result["release"] = dict(release, rules=rules)
    return result



def _journey(data, graph, refs, stories, review, title, storage_key, mode):
    """Normalize opt-in journey content for the isolated review workspace."""
    source = data.get("journey")
    if source is None:
        return None
    if not isinstance(source, dict):
        raise ValueError("journey must be an object")
    authored_prs = source.get("prs")
    if not isinstance(authored_prs, dict):
        raise ValueError("journey.prs must be an object keyed by graph PR key")
    graph_prs = graph.get("prs", [])
    graph_by_key = {pr.get("key"): pr for pr in graph_prs}
    keys = list(authored_prs)
    graph_keys = set(graph_by_key)
    if set(authored_prs) != graph_keys:
        missing, extra = sorted(graph_keys - set(authored_prs)), sorted(set(authored_prs) - graph_keys)
        details = []
        if missing:
            details.append("missing " + ", ".join(missing))
        if extra:
            details.append("unknown " + ", ".join(extra))
        raise ValueError("journey.prs must cover each graph PR exactly (" + "; ".join(details) + ")")

    # Build a canonical file index once. IDs remain the author-facing PR:path refs;
    # node/index point into graph-data/diff-data so diffs are not copied into scenario-data.
    file_records = {}
    node_owner = {}
    node_meta = {}
    for pr in graph_prs:
        for node in pr.get("nodes", []):
            node_id = node["id"]
            node_owner[node_id] = pr["key"]
            node_meta[node_id] = node
    for ref, (node, index, diff) in refs.files.items():
        pr_key, path = ref.split(":", 1)
        node_data = node_meta[node]
        file_records[ref] = {
            "id": ref, "pr": pr_key, "path": path, "node": node, "index": index,
            "role": node_data.get("role") or node_data.get("label") or path,
            "layer": node_data.get("layer") or "Other",
            "critical": node_data.get("attention") == "risky",
        }

    # Graph direction is from a dependent node to the node it uses.
    dependencies = {key: set() for key in keys}
    node_to_pr = dict(node_owner)
    for edge in graph.get("crossEdges", []):
        owner, target = node_to_pr.get(edge.get("from")), node_to_pr.get(edge.get("to"))
        if owner and target and owner != target:
            dependencies[owner].add(target)

    prs = []
    for key in keys:
        raw = graph_by_key[key]
        where = f"journey.prs.{key}"
        authored = authored_prs[key]
        intent = _fields(authored, where, "short group goal fit before after evidence source")
        group_description = _text(authored["groupDescription"], f"{where}.groupDescription") if "groupDescription" in authored else None
        focus = [_text(x, f"{where}.focus[{i}]") for i, x in enumerate(
            _array(authored.get("focus"), f"{where}.focus", required=True))]
        layers = []
        for i, layer in enumerate(_array(authored.get("layers", []), f"{where}.layers")):
            loc = f"{where}.layers[{i}]"
            item = _fields(layer, loc, "file label detail")
            resolved = refs.resolve(item["file"], loc)
            item["file"] = resolved["ref"]
            if item["file"] not in file_records:
                raise ValueError(f"{loc}.file must refer to a changed file")
            if resolved["ref"].split(":", 1)[0] != key:
                raise ValueError(f"{loc}.file must belong to PR {key}")
            layers.append(item)
        tests = []
        for i, ref in enumerate(_array(authored.get("tests", []), f"{where}.tests")):
            resolved = refs.resolve(ref, f"{where}.tests[{i}]")
            if resolved["ref"].split(":", 1)[0] != key:
                raise ValueError(f"{where}.tests[{i}] must belong to PR {key}")
            tests.append(resolved["ref"])
        examples = _examples(authored.get("examples", []), f"{where}.examples", "title input before after")
        if not examples:
            raise ValueError(f"{where}.examples must include at least one example")
        intent.update(focus=focus, layers=layers, tests=tests, examples=examples)
        display_name = str(raw.get("name") or key)
        base, head = raw.get("base") or "", raw.get("tip") or ""
        # Captures pin full commits. Never attach a stale capture to a new tip.
        for check in source.get("v2", {}).get("checks", []):
            capture = check.get("capture") or {}
            if (capture.get("pr") == key and base and head
                    and str(capture.get("base", "")).startswith(base)
                    and str(capture.get("tip", "")).startswith(head)):
                base, head = capture["base"], capture["tip"]
                break
        row = {
            "id": key, "name": display_name, "title": raw.get("title") or display_name,
            "short": intent["short"], "group": intent["group"],
            "sha": raw.get("tip") or "", "head": raw.get("tip") or "",
            "verificationHead": head, "verificationBase": base,
            "repo": raw["repo"] if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", str(raw.get("repo") or "")) else "",
            "depends": [dep for dep in keys if dep in dependencies[key]],
            "verification": "", "intent": intent, "examples": examples,
        }
        if group_description is not None:
            intent["groupDescription"] = group_description
            row["groupDescription"] = group_description
        prs.append(row)

    # Attach verification text to its PR row; existing verification records retain
    # their detailed, authored checks in the legacy payload.
    verification = {item["pr"]: item for item in data.get("verification", []) if isinstance(item, dict)}
    for pr in prs:
        item = verification.get(pr["id"])
        if item:
            recorded = [f"Recorded SHA: {item['sha']}"] if item.get("sha", "").strip() else []
            pr["verification"] = "; ".join(recorded + [
                f"{label}: {item[label]}" for label in ("tests", "browser", "device", "ci", "details")
                if isinstance(item.get(label), str) and item[label].strip()
            ])

    # The iframe app consumes a compact, file-ID based version of the existing
    # walkthroughs. Keep the fully resolved legacy form at the scenario-data root.
    view_stories = []
    story_inputs = _array(data.get("stories"), "stories", required=True)
    for i, (raw, resolved) in enumerate(zip(story_inputs, stories)):
        short = _text(raw.get("short", resolved["title"]), f"stories[{i}].short")
        group = _text(raw.get("group", "Other"), f"stories[{i}].group")
        selected = []
        pairs = raw.get("examples", [])
        for j, pair in enumerate(_array(pairs, f"stories[{i}].examples")):
            if (not isinstance(pair, list) or len(pair) != 2 or pair[0] not in authored_prs
                    or type(pair[1]) is not int or not 0 <= pair[1] < len(authored_prs[pair[0]].get("examples", []))):
                raise ValueError(f"stories[{i}].examples[{j}] must be [known PR key, valid example index]")
            selected.append(pair)
        view_stories.append({
            "title": resolved["title"], "short": short, "group": group,
            "summary": resolved["summary"], "why": resolved["why"], "rows": resolved["rows"],
            "steps": [dict(step, file=step["ref"]) for step in resolved["steps"]],
            "tests": [test["ref"] for test in resolved["tests"]], "examples": selected,
        })

    findings = []
    for i, (raw, resolved) in enumerate(zip(_array(data.get("review"), "review"), review)):
        examples = _examples(raw.get("examples", []), f"review[{i}].examples", "title input result takeaway")
        if not examples:
            raise ValueError(f"review[{i}].examples must include at least one example")
        finding = dict(resolved)
        finding["file"] = finding.pop("ref")
        finding["examples"] = examples
        findings.append(finding)

    peer_data = None
    if "peer" in source:
        if mode != "review":
            raise ValueError("journey.peer is only valid with --mode review")
        peer = source["peer"]
        fields = _fields(peer, "journey.peer", "author repo base head url status description recommendation reason")
        if fields["recommendation"] not in ("Approve", "Comment", "Request changes"):
            raise ValueError("journey.peer.recommendation must be Approve, Comment, or Request changes")
        claims = []
        statuses = ("Verified", "Partial", "Unverified")
        for i, claim in enumerate(_array(peer.get("claims", []), "journey.peer.claims")):
            loc = f"journey.peer.claims[{i}]"
            item = _fields(claim, loc, "claim status evidence")
            if item["status"] not in statuses:
                raise ValueError(f"{loc}.status must be one of {statuses}")
            resolved = refs.resolve(claim.get("file"), loc, claim)
            item.update(file=resolved["ref"], node=resolved["node"], index=resolved["index"],
                        line=resolved["line"], side=resolved["side"])
            claims.append(item)
        discussion = []
        for i, entry in enumerate(_array(peer.get("discussion", []), "journey.peer.discussion")):
            loc = f"journey.peer.discussion[{i}]"
            item = _fields(entry, loc, "author body url")
            if not item["url"].startswith("https://"):
                raise ValueError(f"{loc}.url must use https")
            discussion.append(item)
        if fields["url"] and not fields["url"].startswith("https://"):
            raise ValueError("journey.peer.url must use https")
        peer_data = dict(fields, claims=claims, discussion=discussion)

    extras = {}
    if "v2" in source:
        v2 = _v2(source["v2"], graph, stories, refs, review)
        extras["v2"] = v2
        extras["parts"] = [p["parts"] for p in graph.get("parents", []) if p.get("parts")]
        extras["outdated"] = [
            pr["key"] for pr in graph_prs
            if v2["revisions"][pr["key"]] != f"{pr.get('base', '')}..{pr.get('tip', '')}"
        ]
    return {
        **extras,
        "mode": mode, "peer": peer_data, "storageKey": storage_key, "title": title,
        "overview": data.get("overview", ""), "prs": prs, "files": list(file_records.values()),
        "stories": view_stories, "findings": findings,
    }


def prepare(data, graph, diffs, title, storage_key, mode="self"):
    """Return a canonical payload. Never trust authored graph IDs or file indices."""
    out = _fields(data, "scenarios", "overview")
    out.update(title=_text(title, "title"), storageKey=_text(storage_key, "storageKey"))
    refs = _References(graph, diffs)
    stories = _array(data.get("stories"), "stories", required=True)
    out["stories"] = [_story(x, f"stories[{i}]", refs) for i, x in enumerate(stories)]
    review = _array(data.get("review"), "review")
    out["review"] = [_review(x, f"review[{i}]", refs, len(stories)) for i, x in enumerate(review)]
    if len({x["id"] for x in out["review"]}) != len(review):
        raise ValueError("review IDs must be unique")
    out["verification"] = []
    keys = {p["key"] for p in graph["prs"]}
    for i, row in enumerate(_array(data.get("verification", []), "verification")):
        fields = _fields(row, f"verification[{i}]", "pr sha tests browser device ci details")
        if fields["pr"] not in keys:
            raise ValueError(f"verification[{i}] refers to an unknown PR")
        out["verification"].append(fields)
    journey = _journey(data, graph, refs, out["stories"], out["review"], title, storage_key, mode)
    if journey is not None:
        out["journey"] = journey
    return out


def validate_embedded(data, graph, diffs, mode=None):
    """Resolve refs again so a stale index cannot silently open a different file."""
    _fields(data, "scenario-data", "title storageKey")
    source = dict(data)
    if "journey" in source:
        view = data["journey"]
        source["journey"] = {"prs": {item["id"]: item["intent"] for item in view["prs"]}}
        if "v2" in view:
            source["journey"]["v2"] = view["v2"]
        if view.get("peer") is not None:
            source["journey"]["peer"] = view["peer"]
    source["stories"] = []
    for story in _array(data.get("stories"), "stories"):
        _fields(story, "story", "title")
        tests = [_fields(test, "test", "ref")["ref"]
                 for test in _array(story.get("tests"), "tests")]
        source["stories"].append(dict(story, tests=tests))
    if prepare(source, graph, diffs, data["title"], data["storageKey"], mode or data.get("journey", {}).get("mode", "self")) != data:
        raise ValueError("scenario-data does not match the current graph and diffs")
