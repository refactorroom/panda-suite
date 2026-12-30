"""Compile the invocation allowlist and local read graph. Never execute prose."""

import hashlib
import json
import re
from graphlib import TopologicalSorter
from pathlib import Path

if __package__:
    from .catalog import OWNERS, ROOT, digest, read_json, resolve_catalog
    from .export_catalog import public_catalog
    from .package_inventory import inventory, policy_errors
else:
    from catalog import OWNERS, ROOT, digest, read_json, resolve_catalog
    from export_catalog import public_catalog
    from package_inventory import inventory, policy_errors


def require(condition, detail):
    if not condition:
        raise ValueError(f"COMPOSITION: {detail}")


def local(folder, name):
    require(isinstance(name, str) and name and Path(name).as_posix() == name
            and not Path(name).is_absolute() and ".." not in Path(name).parts
            and "\\" not in name, "invalid local path")
    path = folder / name
    require(path.is_file() and path.resolve() == path.absolute(), name)
    return path


# Executable grants live exclusively in the manifest. Catch direct calls in
# instructions as well as relays in local guides. Review indirect prose by hand.
def call_pattern(catalog):
    aliases = {name.removeprefix("panda-") for name in catalog}
    aliases.update(name.replace("-", " ") for name in tuple(aliases))
    short = "|".join(map(re.escape, sorted(aliases, key=len, reverse=True)))
    return re.compile(
        r"\b(?:invoke|dispatch|call|activate|load|delegate|run|use|apply|launch|route)\s+"
        r"(?:(?:to|and apply|the skill|skill|available)\s+)?"
        r"[`*]*(?:[/\$])?((?:[\w-]+:)?(?:panda-(?!suite\b|case\b)[\w-]+|buddhist-method)|"
        r"\{[^}]+\}|<[^>]+>|\$\w+|(?:panda\s+)?(?:" + short + r")(?![\w-]|\.dev))", re.I
    )


def check_edges(root, catalog, edges):
    require(isinstance(edges, list), "edge list")
    allowed = set()
    seen = set()
    transitions = TopologicalSorter()
    for row in edges:
        require(isinstance(row, dict) and set(row) == {"from", "kind", "to", "source", "trigger"}
                and all(isinstance(x, str) and x.strip() for x in row.values()), "edge fields")
        owner, kind, target = row["from"], row["kind"], row["to"]
        key = owner, target
        require(owner in catalog and target in catalog and owner != target and key not in seen, key)
        seen.add(key)
        source = local(root / "skills" / owner, row["source"])
        require(source.suffix == ".md" and row["trigger"] in source.read_text(), source)
        require(kind in ("invoke", "recommend", "handoff"), kind)
        if kind != "recommend":
            transitions.add(owner, target)
        if kind == "invoke":
            require(owner in OWNERS and target not in OWNERS, key)
            allowed.add(key)
        if kind == "handoff":
            require(target in OWNERS, key)
        if owner == "panda-lead":
            require(f'| {row["trigger"]} | `{target}` |' in source.read_text(), key)
    try:
        transitions.prepare()
    except ValueError as exc:
        raise ValueError("COMPOSITION: cyclic transition") from exc
    for owner in ("panda-lead", "panda-craft"):
        require({n for o, n in allowed if o == owner} == catalog.keys() - OWNERS, owner)
    require({e["to"] for e in edges if e["from"] == "panda-lead" and e["kind"] == "handoff"}
            == OWNERS - {"panda-lead"}, "terminal owner handoffs")


# Hash canonical, name-sorted per-skill file maps captured from each release.
# Newly generated catalog data must not silently change trusted predecessor bytes.
LEGACY = {
    "v2.2.0": "1ffad0603bd96eef7067222bbe201c2d94fe0b9e788fa204a813d3a931d4b198",
    "pre-tier": "5be5ff633d578a651dcf1212aa960082b1f8607f8b3b9cb85f596f15fc72dac9",
    "v2.3.0": "7678ecb68b94f3c273621f24a17616a20e27739a7ac27d5e55374c5ef92dd76f",
}


def compile_edges(root, catalog):
    doc = read_json(root / "contracts/composition.json")
    require(set(doc) == {"schema_version", "edges", "legacy"}
            and type(doc["schema_version"]) is int and doc["schema_version"] == 1, "version")
    generations = doc["legacy"]
    require(set(generations) == set(LEGACY), "legacy generations")
    for label, snapshots in generations.items():
        require(isinstance(snapshots, dict) and snapshots and
                all(name in catalog and isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)
                    for name, value in snapshots.items()), label)
        data = json.dumps(snapshots, sort_keys=True, separators=(",", ":")).encode()
        require(hashlib.sha256(data).hexdigest() == LEGACY[label], "legacy digest " + label)
    edges = doc["edges"]
    check_edges(root, catalog, edges)
    resources = read_json(root / "contracts/resources.json")
    require(resources.keys() == catalog.keys(), "resource coverage")
    calls = call_pattern(catalog)
    for name, entry in resources.items():
        folder = root / "skills" / name
        loads = entry["loads"]
        try:
            list(TopologicalSorter(loads).static_order())
        except ValueError as exc:
            raise ValueError(f"COMPOSITION: read cycle in {name}") from exc
        for source, children in loads.items():
            local(folder, source)
            for target, trigger in children.items():
                local(folder, target)
                require(isinstance(trigger, str) and trigger.strip(), target)
                edges.append({"from": name, "kind": "read", "to": target,
                              "source": source, "trigger": trigger})
        for path in folder.rglob("*.md"):
            text = re.sub(r"```.*?```", "", path.read_text(), flags=re.S)
            # Invocation is a typed edge, never a free-form command in prose.
            if re.search(r"(?im)^(?:[ #>*-]|\d+[.)])*(?:invoke|dispatch|delegate to|call skill)\b", text):
                raise ValueError(f"COMPOSITION: untyped call in {path.relative_to(root)}")
            for match in calls.finditer(text):
                target = match[1]
                if match[0].endswith("`git") and text[match.end():].startswith(" "):
                    continue
                if target in ("PANDA-ADLC", "PANDA-LOOP"):
                    continue
                if (path.name in ("README.md", "commands.md") and match[0].lower().startswith("use `$")
                        and target in (name, "panda-suite:" + name)):
                    continue
                raise ValueError(f"COMPOSITION: {path.relative_to(root)}: {match[0]}")
    return doc


def contract(root=ROOT):
    root = root.resolve()
    catalog = resolve_catalog(root)
    errors = policy_errors(root, catalog)
    if errors:
        raise ValueError("\n".join(errors))
    files = inventory(root)
    doc = compile_edges(root, catalog)
    doc["profiles"] = digest(root / "profiles.json")
    doc["catalog"] = public_catalog(root)
    doc["skills"] = {}
    for name, header in catalog.items():
        raw = (root / "skills" / name / "SKILL.md").read_bytes()
        end = raw.index(b"\n---\n") + 5
        doc["skills"][name] = dict(
            header=header, header_sha256=hashlib.sha256(raw[:end]).hexdigest(),
            implicit=name not in OWNERS, files=files[name],
        )
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def bound_checker(root, projection):
    path = root / "bin/contract-checks.js"
    bound = hashlib.sha256(projection.encode()).hexdigest()
    result, count = re.subn(r"^const contractDigest = '[^']+';$",
                            f"const contractDigest = '{bound}';", path.read_text(), flags=re.M)
    require(count == 1, "missing contract binding")
    return result
