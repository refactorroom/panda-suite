"""Validate plan data. Never evaluate verification commands."""

import argparse
import json
import re
import unicodedata
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

import jsonschema

if __package__:
    from .catalog import ROOT, read_json, unique
else:
    from catalog import ROOT, read_json, unique


def trusted_root(root):
    return root.is_absolute() and root.is_dir() and root.resolve() == root


def safe(path, root):
    if not trusted_root(root):
        return False
    if any(c in path for c in "\\:*?[]\0") or any(x in ("", ".", "..") for x in path.split("/")):
        return False
    p = root
    for part in path.split("/"):
        p = p / part
        if p.is_symlink():
            return False
    return p.resolve().is_relative_to(root.resolve())


def intersects(a, b):
    def normalized(path):
        return unicodedata.normalize("NFC", path).casefold() + "/"

    for x in map(normalized, a):
        for y in map(normalized, b):
            if x.startswith(y) or y.startswith(x):
                return (x, y)


PLACEHOLDERS = {"", "todo", "tbd", "...", "-", "n/a", "none"}


def resource_id(value):
    """Use one spelling for equivalent resource names before comparing them."""
    name = unicodedata.normalize("NFKC", value).strip().casefold()
    kind, sep, key = name.partition(":")
    if not sep:
        return name
    kind, key = kind.strip(), key.strip()
    if not kind or not key or kind == "unknown":
        return "unknown"
    if kind == "database":
        kind = "db"
    if kind == "port" and key.isdecimal():
        key = str(int(key))
    return f"{kind}:{key}"


def resolve_resources(graph, aliases):
    """Resolve owner-supplied aliases on a copy before admission, including resume.

    Use alias:<name> for unresolved handles. Without a binding they run alone.
    Never infer a binding or permission from the plan narrative.
    """
    if graph["schema_version"] != 2:
        raise ValueError("resource aliases require v2")
    if not isinstance(aliases, dict) or not all(
        isinstance(name, str) and name.strip() for pair in aliases.items() for name in pair
    ):
        raise ValueError("invalid or ambiguous resource alias")
    mapping = {}
    for source, dest in aliases.items():
        key, target = resource_id(source), resource_id(dest)
        if not key or not target or key == "unknown" or key in mapping:
            raise ValueError("invalid or ambiguous resource alias")
        mapping[key] = target

    def resolve(value):
        name = resource_id(value)
        seen = set()
        while name in mapping:
            if name in seen:
                raise ValueError("cyclic resource alias")
            seen.add(name)
            name = mapping[name]
        return name

    # Check every chain, since an unused cycle still makes the mapping untrustworthy.
    for name in mapping:
        resolve(name)
    tasks = []
    for task in graph["tasks"]:
        names = [resolve(name) for name in task["shared_mutable_state"]]
        if len(set(names)) != len(names):
            raise ValueError("duplicate resource after alias resolution")
        tasks.append(dict(task, shared_mutable_state=names))
    return dict(graph, tasks=tasks)


def validate_graph(graph, root=ROOT):
    version = graph.get("schema_version") if isinstance(graph, dict) else None
    if type(version) is not int or version not in (1, 2):
        return ["unsupported plan schema version"]
    filename = "plan.schema.json" if version == 1 else "plan-v2.schema.json"
    schema = read_json(ROOT / "tests/schemas" / filename)
    errors = [e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(graph)]
    if errors:
        return errors
    if version == 2:
        try:
            resolve_resources(graph, {})
        except ValueError as error:
            errors.append(str(error))
        if graph["integration_cmd"] is not None and graph["integration_cmd"].strip().lower() in PLACEHOLDERS:
            errors.append("placeholder integration check")
        for task in graph["tasks"]:
            check = task["acceptance_check"]
            if (check.get("command") != task["verify_cmd"]
                    or any(value.strip().lower() in PLACEHOLDERS for value in check.values())):
                errors.append(f"{task['id']}: invalid acceptance check")
    tasks = {t["id"]: t for t in graph["tasks"]}
    if len(tasks) != len(graph["tasks"]):
        errors.append("duplicate ID")
    edges = {}
    for key, t in tasks.items():
        edges[key] = set(t["depends_on"])
        if edges[key] - tasks.keys():
            errors.append(f"{key}: missing {sorted(edges[key] - tasks.keys())}")
        for p in t["owns_paths"] + t["read_paths"]:
            if not safe(p, root):
                errors.append(f"{key}: unsafe path {p}")
    if errors:
        return errors
    closure = {}
    try:
        for key in TopologicalSorter(edges).static_order():
            prior = set(edges[key])
            for parent in edges[key]:
                prior.update(closure[parent])
            for other in closure.keys() - prior:
                paths = intersects(tasks[key]["owns_paths"], tasks[other]["owns_paths"])
                if paths:
                    errors.append(f"{key}/{other}: overlapping writes {paths}")
            closure[key] = prior
    except CycleError as e:
        errors.append(f"cycle {e.args[1]}")
    return errors


class PlanIssue(ValueError):
    """Only fixed messages and schema-validated task IDs reach portable diagnostics."""

    def __init__(self, message, task=None):
        super().__init__(message)
        self.diagnostic = dict(code="PLAN_MISMATCH", severity="error", message=message)
        if task:
            self.diagnostic["task"] = task


def manual(body, prefix, task=None, check=None):
    for field in ("action", "expected"):
        matches = re.findall(r"(?mi)^[ \t]*" + prefix + " " + field + r":[ \t]*(.*)$", body)
        if len(matches) != 1 or matches[0].strip().lower() in PLACEHOLDERS:
            raise PlanIssue(
                "Provide exactly one non-placeholder " + prefix + " " + field + ": line.", task
            )
        if check and matches[0].strip() != check[field]:
            raise PlanIssue("Match the manual acceptance check to its task prose.", task)


def parse_plan(markdown, *, root):
    if not trusted_root(root):
        raise ValueError("invalid project root")
    lines = markdown.splitlines()
    prose = []
    graph = None
    in_graph = False
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if re.match(r"^ {0,3}#{1,2}\s", line):
            in_graph = False
        if re.fullmatch(r" {0,3}##[ \t]+Task graph(?:[ \t]+#+)?[ \t]*", line):
            in_graph = True
            if graph is not None:
                raise ValueError("duplicate graph")
            while i < len(lines) and not lines[i].strip():
                i += 1
            if i == len(lines) or lines[i].strip() != "```json":
                raise ValueError("missing JSON fence")
            start = i + 1
            i = start
            while i < len(lines) and lines[i].strip() != "```":
                i += 1
            if i == len(lines):
                raise ValueError("unclosed graph")
            graph = json.loads("\n".join(lines[start:i]), object_pairs_hook=unique)
            if errors := validate_graph(graph, root):
                raise ValueError(errors)
            i += 1
            prose.append(line)
        elif fence := re.match(r"^ {0,3}([~]{3,}|\x60{3,})", line):
            if in_graph and line.strip()[len(fence[1]) :].strip().lower() == "json":
                raise PlanIssue("Keep exactly one JSON fence in the Task graph section.")
            marker = fence[1]
            while i < len(lines) and not re.fullmatch(
                r" {0,3}" + marker[0] + "{" + str(len(marker)) + r",}\s*", lines[i]
            ):
                i += 1
            i += 1
        else:
            prose.append(line)
    if graph is None:
        return None
    sections = {}
    outside = []
    current = None
    for line in prose:
        if re.match(r"^- \[[ xX]\]", line):
            m = re.fullmatch(r"- \[[ xX]\] (\*\*|)([A-Za-z][\w-]*)\1 — (.+)", line)
            if not m or m[2] in sections:
                raise ValueError("invalid or duplicate task")
            current = m[2]
            sections[current] = (m[3].strip(), [])
        elif current and line.startswith((" ", "\t")) and not line.startswith("    "):
            sections[current][1].append(line)
        else:
            if line.strip():
                current = None
            outside.append(line)
    if sections.keys() != {t["id"] for t in graph["tasks"]}:
        raise ValueError("task IDs differ from narrative")
    for task in graph["tasks"]:
        title, body = sections[task["id"]]
        ids = set()
        for line in body:
            for token in line.strip().split():
                if token not in task["acceptance"]:
                    break
                ids.add(token)
        if title != task["title"].strip() or ids != set(task["acceptance"]):
            raise PlanIssue(
                "Match the full checkbox title and list each acceptance ID on an indented line.",
                task["id"],
            )
        if task["verify_cmd"] is None:
            manual("\n".join(body), "Manual", task["id"], task.get("acceptance_check"))
    if graph["integration_cmd"] is None:
        manual("\n".join(outside), "Manual integration")
    return graph


def frontier(graph, verified, running, blocked, limit):
    """Admit from a validated graph. Callers resolve project aliases and block denied IDs."""
    if type(limit) is not int or limit < 0:
        raise ValueError("expected nonnegative capacity")
    if graph["schema_version"] == 2:
        graph = resolve_resources(graph, {})
    tasks = {t["id"]: t for t in graph["tasks"]}
    verified, running, blocked = set(verified), set(running), set(blocked)
    active = [tasks[k] for k in running]

    def effects(task):
        # Preserve distinct handles until the owner has supplied live bindings.
        return {"unknown" if r.startswith("alias:") else r
                for r in task.get("shared_mutable_state", ())}

    reserved = {r for task in active for r in effects(task)}
    batch = []
    for key in sorted(tasks.keys() - verified - running - blocked):
        if len(active) >= limit or "unknown" in reserved:
            break
        task = tasks[key]
        if not set(task["depends_on"]) <= verified - running - blocked:
            continue
        resources = effects(task)
        if reserved.intersection(resources) or (active and "unknown" in resources):
            continue
        if any(
            intersects(task["owns_paths"], a["read_paths"] + a["owns_paths"])
            or intersects(task["read_paths"], a["owns_paths"])
            for a in active
        ):
            continue
        batch.append(key)
        active.append(task)
        reserved.update(resources)
    return batch


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--fixtures", type=Path)
    group.add_argument("--plan")
    cli.add_argument("--root")
    args = cli.parse_args()
    if args.plan is not None:
        root = Path(args.root or ".")
        if str(root) != args.root or not safe(args.plan, root) or not (root / args.plan).is_file():
            cli.error("require --root and safe relative plan")
        plan = parse_plan((root / args.plan).read_text(), root=root)
        print(len(plan["tasks"]) if plan else "Legacy sequential plan")
    else:
        files = list(args.fixtures.glob("*.json"))
        if not files:
            raise SystemExit("No fixtures")
        for path in files:
            errors = validate_graph(read_json(path))
            if bool(errors) != path.name.endswith(".invalid.json"):
                raise SystemExit(f"{path}: unexpected verdict {errors}")
        print(f"{len(files)} graph controls passed")
