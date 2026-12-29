#!/usr/bin/env python3
"""Validate Panda Suite metadata, standalone references, manifests, and scenarios."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import shlex
import unicodedata
from urllib.parse import unquote, urlsplit

import jsonschema
import yaml

PREPARATION = runpy.run_path(str(Path(__file__).with_name("prepare-evaluation.py")))
MAX_SKILL_BYTES = 8192
MAX_SKILL_LINES = 500
PROFILES = json.loads((Path(__file__).resolve().parents[1] / "profiles.json").read_text())
EXPECTED = {name for row in PROFILES["profiles"].values() for name in row["members"]}
FIELDS = {"tier", "disable-model-invocation", "name", "description", "license", "compatibility", "metadata", "allowed-tools"}


class UniqueLoader(yaml.SafeLoader):
    pass


def unique_mapping(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise ValueError(f"duplicate YAML key: {key}")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)


def local_links(path, boundary, standalone=False):
    errors = []
    content = path.read_text(encoding="utf-8")
    # Ignore fenced code: sample commands and examples are not file references.
    content = re.sub(r"```.*?```", "", content, flags=re.S)
    links = re.findall(r"\[[^\]]*\]\(([^)]+)\)", content)
    definitions = {
        " ".join(label.lower().split()): destination
        for label, destination in re.findall(r"(?m)^ {0,3}\[([^\]\n]+)\]:\s*(.+)$", content)
    }
    links.extend(definitions.values())
    for label, reference in re.findall(r"\[([^\]\n]+)\]\[([^\]\n]*)\]", content):
        key = " ".join((reference or label).lower().split())
        if key not in definitions:
            errors.append(f"{path}: undefined reference: {reference or label}")
    if standalone:
        links += re.findall(r"`(references/[^`\s]*)`", content)
    for link in links:
        link = link.strip()
        try:
            link = link[1:link.index(">") if ">" in link else len(link)] if link.startswith("<") else shlex.split(link)[0]
        except (ValueError, IndexError):
            errors.append(f"{path}: malformed reference: {link}")
            continue
        if urlsplit(link).scheme or link.startswith("#"):
            continue
        relative = unquote(link.split("#", 1)[0])
        target = (path.parent / relative).resolve()
        if not target.is_relative_to(boundary.resolve()):
            errors.append(f"{path}: {'standalone ' if standalone else ''}reference escapes boundary: {link}")
        elif not target.exists():
            errors.append(f"{path}: missing reference: {link}")
    return errors


# Original picker inputs are immutable. Historical cases include deliberate
# repeats and earlier invocation policies, so they never earn current credit.
HISTORY = 274
HISTORY_SHA256 = "c0784a0ea48660faef59a9e1fce22b5b683d3ec370d6c27d4f6fb9129dfc7a9f"
CONTROLS = ("positive", "near_miss", "failure", "denied")
FLOORS = {f"panda-{name}": 8 for name in (
    "debugger", "review", "test", "release", "design", "examine", "requirements"
)}
FLOORS.update({"panda-impact": 6, "panda-manual": 5})


def prompt_key(prompt):
    text = unicodedata.normalize("NFKC", prompt).casefold()
    # A selector, capitalization or punctuation alone cannot buy a new case.
    text = re.sub(r"^\s*\$(?:panda-[a-z-]+|buddhist-method)\b", "", text)
    return "".join(c for c in text if c.isalnum())


def scenario_report(root, cases, sidecar, catalog):
    # Local preparations can narrow allowed arms. The replay test separately
    # pins the exact published arm selection and all 274 original records.
    frozen = [{k: v for k, v in c.items() if k != "allowed_arms"} for c in cases[:HISTORY]]
    history = json.dumps(frozen, sort_keys=True).encode()
    if hashlib.sha256(history).hexdigest() != HISTORY_SHA256:
        raise ValueError("historical evaluation selection changed")
    if (not isinstance(sidecar, dict) or set(sidecar) != {"schema_version", "cases"}
            or type(sidecar["schema_version"]) is not int or sidecar["schema_version"] != 1
            or not isinstance(sidecar["cases"], dict)):
        raise ValueError("invalid scenario expectation schema")
    ids = [case["id"] for case in cases]
    if any(not isinstance(k, str) or not k.strip() for k in ids) or len(set(ids)) != len(ids):
        raise ValueError("invalid or duplicate evaluation case id")
    expectations = sidecar["cases"]
    unmatched = set(ids[HISTORY:]) ^ set(expectations)
    if unmatched:
        raise ValueError(f"missing or orphan scenario expectations: {sorted(unmatched)}")

    counts = {name: dict.fromkeys(CONTROLS, 0) for name in catalog}
    seen = {prompt_key(c["prompt"]) for c in cases[:HISTORY]}
    for case in cases[HISTORY:]:
        key = case["id"]
        row = expectations[key]
        fields = {"subject", "stimulus", "route", "fixture", "observe"}
        if isinstance(row, dict) and row.get("stimulus") == "denied":
            fields.add("restriction")
        if not isinstance(row, dict) or set(row) != fields:
            raise ValueError(f"{key}: incomplete expectation")
        subject, kind = row["subject"], row["stimulus"]
        if subject not in catalog or subject != case["skill"] or kind not in CONTROLS:
            raise ValueError(f"{key}: invalid subject or stimulus")
        if row["fixture"] != case["fixture"]:
            raise ValueError(f"{key}: fixture mismatch")
        source = PREPARATION["fixture_source"](root, row["fixture"])
        if not any(p.is_file() for p in source.rglob("*")):
            raise ValueError(f"{key}: empty fixture")
        if (not isinstance(row["observe"], str) or not row["observe"].strip()
                or row["observe"] not in case["checks"]):
            raise ValueError(f"{key}: missing observable check")
        if case.get("allowed_arms") != ["baseline"]:
            raise ValueError(f"{key}: routing controls require baseline only")
        prompt = case["prompt"]
        if kind == "denied":
            restriction = row["restriction"]
            if not isinstance(restriction, str) or not restriction.strip() or restriction not in prompt:
                raise ValueError(f"{key}: missing denied-action restriction")
        normalized = prompt_key(prompt)
        if not normalized or normalized in seen:
            raise ValueError(f"{key}: empty or recycled prompt")
        seen.add(normalized)
        negative = kind == "near_miss"
        if row["route"] != (None if negative else subject):
            raise ValueError(f"{key}: invalid route or nonactivation expectation")
        protected = catalog[subject]["mode"] == "user-only"
        if protected and not negative:
            if not prompt.startswith(f"${subject} "):
                raise ValueError(f"{key}: explicit selection required")
        elif any(name in prompt.casefold() for name in catalog):
            raise ValueError(f"{key}: expected an unnamed stimulus")
        counts[subject][kind] += 1

    gaps = []
    for subject, row in counts.items():
        missing = [kind for kind, count in row.items() if not count]
        floor = FLOORS.get(subject, len(CONTROLS))
        if missing or sum(row.values()) < floor:
            gaps.append(f"{subject}: {sum(row.values())}/{floor}, missing {missing}")
    if gaps:
        raise ValueError("scenario coverage gaps: " + "; ".join(gaps))
    return counts


def validate(root):
    if __name__ == "__main__" and not __package__:
        from catalog import read_json
        from composition import contract
    else:
        from scripts.catalog import read_json
        from scripts.composition import contract
    errors = []
    skill_root = root / "skills"
    actual = {p.name for p in skill_root.iterdir() if p.is_dir()} if skill_root.exists() else set()
    if actual != EXPECTED:
        errors.append(f"skill catalog mismatch: missing={sorted(EXPECTED - actual)}, extra={sorted(actual - EXPECTED)}")
    for name in sorted(actual):
        folder = skill_root / name
        path = folder / "SKILL.md"
        if folder.is_symlink() or any(p.is_symlink() for p in folder.rglob("*")):
            errors.append(f"{name}: symlink not portable")
            continue
        if not path.is_file():
            errors.append(f"{name}: missing SKILL.md")
            continue
        text = path.read_text(encoding="utf-8")
        match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)(.*)", text, re.S)
        if not match:
            errors.append(f"{name}: missing YAML frontmatter")
            continue
        try:
            meta = yaml.load(match[1], Loader=UniqueLoader)
            if not isinstance(meta, dict):
                raise ValueError("frontmatter must be a mapping")
        except (yaml.YAMLError, ValueError, TypeError) as e:
            errors.append(f"{name}: YAML invalid: {e}")
            continue
        skill_name = meta.get("name")
        if not isinstance(skill_name, str) or len(skill_name) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", skill_name) or skill_name != name:
            errors.append(f"{name}: invalid or mismatched name")
        desc = meta.get("description")
        if not isinstance(desc, str) or not 1 <= len(desc.strip()) <= 1024:
            errors.append(f"{name}: invalid description")
        if set(meta) - FIELDS:
            errors.append(f"{name}: unsupported frontmatter fields: {set(meta) - FIELDS}")
        for field, limit in [("compatibility", 500), ("license", None), ("allowed-tools", None)]:
            if field in meta and (not isinstance(meta[field], str) or not meta[field].strip() or (limit and len(meta[field]) > limit)):
                errors.append(f"{name}: invalid {field}")
        if "metadata" in meta and (not isinstance(meta["metadata"], dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in meta["metadata"].items())):
            errors.append(f"{name}: metadata must map strings to strings")
        if not match[2].strip():
            errors.append(f"{name}: empty instructions")
        if len(text.encode("utf-8")) > MAX_SKILL_BYTES or text.count("\n") + 1 > MAX_SKILL_LINES:
            errors.append(f"{name}: SKILL.md exceeds {MAX_SKILL_BYTES} bytes or {MAX_SKILL_LINES} lines")
        for document in folder.rglob("*.md"):
            errors.extend(local_links(document, folder, standalone=True))
    for path in [root / "README.md", root / "README.th.md", *(root / "docs").rglob("*.md")]:
        if path.exists():
            errors.extend(local_links(path, root))
    try:
        portable = json.loads((root / "plugin.json").read_text())
        schema = json.loads((root / "tests/schemas/plugin.schema.json").read_text())
        errors.extend(f"portable manifest: {e.message}" for e in jsonschema.Draft202012Validator(schema).iter_errors(portable))
        for relative in [".claude-plugin/plugin.json", ".codex-plugin/plugin.json"]:
            path = root / relative
            if not path.exists() and relative.startswith(".codex"):
                continue
            host = json.loads(path.read_text())
            if any(host.get(key) != portable.get(key) for key in ["name", "version", "description"]):
                errors.append(f"{relative}: manifest identity drift")
            paths = host.get("skills", "./skills/")
            if paths not in ("./skills/", ["./skills/"]):
                errors.append(f"{relative}: Suite requires canonical ./skills/ path or the default")
            for item in [paths] if isinstance(paths, str) else paths:
                target = (root / item).resolve()
                if not item.startswith("./") or ".." in Path(item).parts or not target.is_relative_to(root.resolve()) or not target.is_dir():
                    errors.append(f"{relative}: invalid skill path: {item}")
        marketplace = json.loads((root / ".claude-plugin/marketplace.json").read_text())
        entry = marketplace["plugins"][0]
        if entry["name"] != portable["name"] or entry["source"] != "./":
            errors.append("Claude marketplace identity/path drift")
        marketplace = json.loads((root / ".agents/plugins/marketplace.json").read_text())
        entry = marketplace["plugins"][0]
        if entry["name"] != portable["name"] or entry["source"] != {"source": "local", "path": "./"}:
            errors.append("Codex marketplace identity/path drift")
        cases = read_json(root / "tests/scenarios/cases.json")
        if {c["skill"] for c in cases} != EXPECTED:
            errors.append("evaluation scenario coverage does not match catalog")
        missing = PREPARATION["DISCOVERY"] - {case["id"] for case in cases}
        if missing:
            errors.append(f"missing discovery scenarios: {sorted(missing)}")
        for case in cases:
            try:
                PREPARATION["allowed_arms"](case)
                PREPARATION["fixture_source"](root, case.get("fixture"))
            except ValueError as exc:
                errors.append(f"{case['id']}: {exc}")
            if not isinstance(case.get("prompt"), str) or not case["prompt"].strip():
                errors.append(f"{case.get('id')}: missing scenario prompt")
            checks = case.get("checks")
            if not isinstance(checks, list) or not checks or any(not isinstance(c, str) or not c.strip() for c in checks):
                errors.append(f"{case.get('id')}: invalid reviewer checks")
        if len({c["id"] for c in cases}) != len(cases):
            errors.append("duplicate evaluation case id")
    except (OSError, ValueError, KeyError, TypeError) as e:
        errors.append(f"package metadata: {e}")
    try:
        catalog = json.loads(contract(root))["catalog"]
        if not errors:
            sidecar = read_json(root / "tests/scenarios/expectations.json")
            scenario_report(root, cases, sidecar, catalog)
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as exc:
        errors.append(str(exc))
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    errors = validate(args.root)
    if errors:
        print("\n".join(errors))
        return 1
    print(f"Validated {len(EXPECTED)} skills, local references, manifests, and scenario coverage")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
