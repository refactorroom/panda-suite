"""Single portable catalog reader. Never executes skill content."""

import hashlib
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate {key}")
        result[key] = value
    return result


class Loader(yaml.SafeLoader):
    pass


Loader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    lambda loader, node: unique(loader.construct_pairs(node)),
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def memberships(registry, names):
    profiles = registry["profiles"]
    if registry["schema_version"] != 1 or set(profiles) != {
        "core",
        "architect",
        "docs-brand",
        "security",
        "full",
    }:
        raise ValueError("invalid profile registry")
    result, declared = {}, set()

    def visit(key, ancestors):
        if key not in profiles or key in ancestors:
            raise ValueError(f"unknown profile or cycle: {ancestors} -> {key}")
        if key in result:
            return result[key]
        entry = profiles[key]
        for field in ("members", "extends"):
            seq = entry[field]
            if not isinstance(seq, list) or len(seq) != len(set(seq)):
                raise ValueError(f"{key}: invalid {field}")
        selected = set(entry["members"])
        if selected & declared or selected - names:
            raise ValueError(f"{key}: duplicate or unknown member")
        declared.update(selected)
        for parent in entry["extends"]:
            selected.update(visit(parent, ancestors + [key]))
        result[key] = selected
        return selected

    for key in profiles:
        visit(key, [])
    if result["full"] != names:
        raise ValueError("incomplete profile coverage")
    return result


def resolve_catalog(root=ROOT):
    registry = read_json(root / "profiles.json")
    primary = {n: k for k, v in registry["profiles"].items() for n in v["members"]}
    overlays = read_json(root / "contracts/overlays.json")
    if set(overlays) != {"panda-debugger", "buddhist-method"}:
        raise ValueError("wrong overlay set")
    result = {}
    for path in sorted((root / "skills").glob("*/SKILL.md")):
        name = path.parent.name
        header = path.read_text().split("---\n", 2)[1]
        entry = yaml.load(header, Loader)
        meta = entry.setdefault("metadata", {})
        if name in overlays:
            data = overlays[name]
            if digest(path) != data["sha256"] or set(meta) & set(data["metadata"]):
                raise ValueError(f"{name}: stale or conflicting overlay")
            meta.update(data["metadata"])
        if (
            entry["name"] != name
            or not entry["description"].strip()
            or any(not isinstance(x, str) or not x.strip() for x in meta.values())
            or meta.get("invocation_mode") not in {"user-only", "model-allowed", "hybrid"}
            or name not in primary
            or meta.get("profile") != primary[name]
            or not meta.get("token_budget", "").isdigit()
            or not 0 < int(meta["token_budget"]) <= 1900
        ):
            raise ValueError(f"{name}: invalid routing metadata")
        tags = meta.get("capabilities", "").split(",")
        if sorted(set(tags)) != tags or not all(re.fullmatch("[a-z][a-z0-9-]*", t) for t in tags):
            raise ValueError(f"{name}: invalid capabilities")
        result[name] = entry
    memberships(registry, set(result))
    return result


def matrix(catalog):
    lines = [
        "# Invocation matrix",
        "",
        "Generated from skill metadata and digest-bound overlays.",
        "Claude and Agents routing is advisory until tested on a named host version.",
        "A skill choice never grants permission for a write. See [routing](routing.md).",
        "",
        "| Skill | Mode | Primary profile | Trigger and boundary |",
        "| --- | --- | --- | --- |",
    ]
    for name, entry in sorted(catalog.items()):
        m = entry["metadata"]
        lines.append(
            f"| {name} | {m['invocation_mode']} | {m['profile']} | {entry['description']} |"
        )
    return "\n".join(lines) + "\n"
