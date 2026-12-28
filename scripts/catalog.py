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


OWNERS = frozenset("panda-" + n for n in ("lead", "craft", "clean", "correct", "examine", "red", "release", "setup", "verify-bootstrap"))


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
    if type(registry["schema_version"]) is not int or registry["schema_version"] != 1 or set(profiles) != {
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
    try:
        registry = read_json(root / "profiles.json")
        memberships(registry, {p.parent.name for p in (root / "skills").glob("*/SKILL.md")})
    except (ValueError, TypeError, KeyError) as exc:
        raise ValueError(f"PROFILE: {exc}") from exc
    primary = {n: k for k, v in registry["profiles"].items() for n in v["members"]}
    try:
        overlays = read_json(root / "contracts/overlays.json")
    except ValueError as exc:
        raise ValueError(f"OVERLAY: {exc}") from exc
    if set(overlays) != {"panda-debugger", "buddhist-method"}:
        raise ValueError("OVERLAY: wrong overlay set")
    result = {}
    for path in sorted((root / "skills").glob("*/SKILL.md")):
        name = path.parent.name
        text = path.read_text()
        try:
            match = re.match(r"\A---\n(.*?)\n---\n", text, re.S)
            if not match:
                raise ValueError("frontmatter")
            header = match[1]
            entry = yaml.load(header, Loader)
            explicit = name in OWNERS
            tier = "orchestrator" if explicit else "discipline"
            if (not isinstance(entry, dict) or entry.get("tier") != tier
                    or entry.keys() - {"name", "description", "license", "compatibility",
                                       "metadata", "allowed-tools", "tier", "disable-model-invocation"}
                    or entry.get("disable-model-invocation") is not explicit
                    or f"disable-model-invocation: {str(explicit).lower()}" not in header.splitlines()
                    or not isinstance(entry.get("metadata", {}), dict)
                    or not isinstance(entry.get("description"), str)
                    or entry.get("name") != name):
                raise ValueError("invalid invocation fields")
        except (yaml.YAMLError, ValueError, TypeError) as exc:
            raise ValueError(f"HEADER: {name}: {exc}") from exc
        meta = entry.get("metadata", {})
        if name in overlays:
            data = overlays[name]
            if (not isinstance(data, dict) or set(data) != {"sha256", "metadata"}
                    or not isinstance(data["metadata"], dict)
                    or set(data["metadata"]) != {"invocation_mode", "profile", "token_budget", "capabilities"}
                    or digest(path) != data["sha256"] or "metadata" in entry):
                raise ValueError(f"OVERLAY: {name}: stale or conflicting overlay")
            entry["metadata"] = meta = data["metadata"]
        if (
            entry["name"] != name
            or not entry["description"].strip()
            or any(not isinstance(x, str) or not x.strip() for x in meta.values())
            or (meta.get("invocation_mode") == "user-only") != explicit
            or meta.get("invocation_mode") not in {"user-only", "model-allowed", "hybrid"}
            or name not in primary
            or meta.get("profile") != primary[name]
            or not meta.get("token_budget", "").isdigit()
            or not 0 < int(meta["token_budget"]) <= 1900
        ):
            raise ValueError(f"HEADER: {name}: invalid routing metadata")
        tags = meta.get("capabilities", "").split(",")
        if sorted(set(tags)) != tags or not all(re.fullmatch("[a-z][a-z0-9-]*", t) for t in tags):
            raise ValueError(f"{name}: invalid capabilities")
        result[name] = entry
    if not OWNERS <= result.keys():
        raise ValueError("HEADER: missing orchestrator")
    return result


def matrix(catalog):
    lines = [
        "# Invocation matrix",
        "",
        "Generated from skill metadata and digest-bound overlays.",
        "Claude and Agents routing is advisory until tested on a named host version.",
        "A skill choice never grants permission for a write. See [routing](routing.md).",
        "",
        "| Skill | Tier | Mode | Primary profile | Trigger and boundary |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, entry in sorted(catalog.items()):
        m = entry["metadata"]
        lines.append(
            f"| {name} | {entry['tier']} | {m['invocation_mode']} | {m['profile']} | {entry['description']} |"
        )
    return "\n".join(lines) + "\n"
