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


def safe(path, root):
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


def validate_graph(graph, root=ROOT):
    schema = read_json(ROOT / "tests/schemas/plan.schema.json")
    errors = [e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(graph)]
    if errors:
        return errors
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


def parse_plan(markdown):
    parts = re.split(r"(?m)^## Task graph[ \t]*$", markdown)
    if len(parts) == 1:
        return None
    if len(parts) != 2:
        raise ValueError("duplicate graph")
    match = re.match(r"\s*```json\n(.*?)\n```", parts[1], re.S)
    if not match:
        raise ValueError("missing JSON fence")
    graph = json.loads(match[1], object_pairs_hook=unique)
    if errors := validate_graph(graph):
        raise ValueError(errors)
    narrative = parts[0] + parts[1][match.end() :]
    entries = re.split(r"(?m)^- \[[ xX]\] (?:\*\*)?([A-Za-z][\w-]*)\b", narrative)
    if sorted(entries[1::2]) != sorted(t["id"] for t in graph["tasks"]):
        raise ValueError("task IDs differ from narrative")
    sections = dict(zip(entries[1::2], entries[2::2]))
    for t in graph["tasks"]:
        body = sections[t["id"]]
        if t["title"] not in body.splitlines()[0] or not set(t["acceptance"]) <= set(
            re.findall(r"[\w-]+", body)
        ):
            raise ValueError(f"{t['id']}: title or acceptance mismatch")
        if t["verify_cmd"] is None and "manual" not in body.lower():
            raise ValueError("missing manual verification")
    if graph["integration_cmd"] is None and "manual integration" not in narrative.lower():
        raise ValueError("missing manual integration")
    return graph


def frontier(graph, verified, running, blocked, limit):
    """Caller withholds tasks without authority or inputs. Use limit one for unknown effects."""
    tasks = {t["id"]: t for t in graph["tasks"]}
    active = [tasks[k] for k in running]
    batch = []
    for key in sorted(tasks.keys() - set(verified) - set(running) - set(blocked)):
        t = tasks[key]
        if len(batch) >= limit or not set(t["depends_on"]) <= set(verified):
            continue
        if any(
            intersects(t["owns_paths"], a["read_paths"] + a["owns_paths"])
            or intersects(t["read_paths"], a["owns_paths"])
            for a in active
        ):
            continue
        batch.append(key)
        active.append(t)
    return batch


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--fixtures", type=Path)
    group.add_argument("--plan", type=Path)
    args = cli.parse_args()
    if args.plan:
        plan = parse_plan(args.plan.read_text())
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
