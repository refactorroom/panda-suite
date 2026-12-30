"""Verify surface-specific projections. Only generated fields are writable."""

import argparse
import hashlib
import re
import json

if __package__:
    from .catalog import ROOT, matrix, memberships, read_json, resolve_catalog
    from .composition import bound_checker, contract
    from .export_catalog import public_catalog
    from .package_inventory import inventory, policy_errors
    from .release_index import MANIFESTS, check_manifest, projections
else:
    from catalog import ROOT, matrix, memberships, read_json, resolve_catalog
    from composition import bound_checker, contract
    from export_catalog import public_catalog
    from package_inventory import inventory, policy_errors
    from release_index import MANIFESTS, check_manifest, projections


def docs_errors(path, text):
    words = (
        "profiles list",
        "explain panda-plan",
        "doctor --json",
        "validate plan",
        "--root",
        "--all",
        "--skill",
        "--profile",
        "--destination",
        "--dry-run",
        "--yes",
        "--non-interactive",
        "--stub",
        "PANDA_SUITE_SKIP_UPDATE_CHECK=1",
        "init",
        "install",
        "update",
        "doctor",
        "rollback",
        "core",
        "architect",
        "security",
        "docs-brand",
        "full",
        "user-only",
        "model-allowed",
        "hybrid",
        "invocation_mode",
        "token_budget",
        "capabilities",
        "intent.json",
        "state.before",
        "v2",
    )
    return [f"{path}: missing {word}" for word in words if word not in text]


def guidance_errors(root, catalog):
    """Check reviewed current claims. Do not rewrite prose or scan frozen release pages."""
    errors = []
    profiles = memberships(read_json(root / "profiles.json"), set(catalog))
    sizes = {name: len(entries) for name, entries in profiles.items()}
    owners = sorted(name.removeprefix("panda-").replace("-", " ").title()
                    for name, item in catalog.items() if item["tier"] == "orchestrator")
    eligible = len(catalog) - len(owners)
    if (len(owners), eligible) != (9, 26):
        return ["skills: expected 9 explicit orchestrators and 26 disciplines"]
    if sizes != {"core": 8, "architect": 14, "security": 5, "docs-brand": 4, "full": 35}:
        errors.append("profiles.json: reviewed membership counts changed")

    # Keep the translated owner lists tied to the same catalog as the invocation matrix.
    named = ", ".join(owners[:-1])
    claims = {
        "README.md": (
            "Lead requires explicit invocation.",
            "Direct Plan checks the work locally. It never loads or dispatches peers.",
            f"Codex may choose among {eligible} eligible skills. {named} and {owners[-1]} "
            "request explicit selection through `policy.allow_implicit_invocation: false`",
            "user-only requires explicit invocation",
        ),
        "README.th.md": (
            "หากต้องการให้ Lead ประสานงาน ต้องเรียกเองอย่างชัดเจน",
            "เมื่อเรียก Plan โดยตรง ให้ตรวจงานเอง ห้ามโหลดหรือเรียกทักษะอื่น",
            f"Codex เลือกได้อัตโนมัติ {eligible} ทักษะ ส่วน {named} และ {owners[-1]} "
            "กำหนด `policy.allow_implicit_invocation: false` ให้ผู้ใช้เลือกเอง",
            "user-only ต้องเรียกโดยตรง",
        ),
        "docs/architecture.md": (
            f"{len(catalog)} independently installable skills across five profiles",
            f"Nine orchestrators require explicit selection. The other {eligible} are disciplines.",
            f"same {len(catalog)} folders",
            "Direct Plan checks alternatives, impact and defects locally",
            "It never loads peers or dispatches work.",
            "Plan returns the result to Craft once.",
            "stops at Phase 4 for explicit Craft selection",
        ),
        "docs/routing.md": (
            "Only explicitly selected Lead coordinates the work.",
            "A required Craft gate stops for a separate explicit handoff.",
            "Direct Plan compares alternatives, traces consumers and checks defect evidence locally.",
            "No discipline invokes another skill.",
            "Plan requesting another skill’s instructions or dispatching it fails",
        ),
        "docs/panda-craft.md": (
            "Plan works directly on new plans and substantive revisions.",
            "explicitly selected Craft, Plan returns one handoff to that coordinator.",
        ),
        "docs/skills/panda-plan.md": (
            "without loading or dispatching peers.",
            "explicitly selected Craft to coordinate the work, Plan returns the plan to Craft once.",
        ),
        "site/index.md": ("core, architect, security, docs-brand or full",),
    }
    for path, required in claims.items():
        raw = (root / path).read_text()
        text = " ".join(raw.split())
        for claim in required:
            if claim not in text:
                errors.append(f"{path}: review guidance for {claim!r}")
        if path in ("README.md", "README.th.md"):
            names = re.findall(r"^\| `(panda-[a-z-]+|buddhist-method)` \|", raw, re.MULTILINE)
            if sorted(names) != sorted(catalog):
                errors.append(f"{path}: catalog table drift")
            for profile, size in sizes.items():
                if not re.search(rf"\b{re.escape(profile)} \({size}\b", text):
                    errors.append(f"{path}: expected {size} skills in {profile}")
        # Reject the old implicit-dispatch rule even if the correct guidance is still present.
        if re.search(r"\bPlan (?:automatically |may |should |must )?"
                     r"(?:(?:coordinate|dispatch|load|invoke|delegate|call)s?\b|"
                     r"(?:โหลด|เรียก|ประสาน|ส่งงาน)(?:ใช้|ให้)? ?(?:Brainstorm|Impact|ทักษะอื่น))",
                     text, re.IGNORECASE):
            errors.append(f"{path}: implicit Plan dispatch")
    return errors


def parity(root=ROOT, write=False):
    errors = []
    suite = read_json(root / "package.json")
    rules = read_json(root / "contracts/surfaces.json")
    catalog = resolve_catalog(root)
    errors.extend(policy_errors(root, catalog))
    if errors:
        return errors
    identity = dict(
        name=suite["name"],
        version=suite["version"],
        description=rules["plugin_description"],
        repository=suite["repository"]["url"].removeprefix("git+").removesuffix(".git"),
    )
    if (
        suite["license"] != rules["notices"]
        or suite["description"] != rules["installer_description"]
    ):
        errors.append("package description or license drift")
    if not {"profiles.json", "bin", "skills", "SOURCE_NOTICES.md", "LICENSE", *MANIFESTS} <= set(
        suite["files"]
    ):
        errors.append("package files missing")
    cli = root / "bin/panda-suite.js"
    if (suite.get("bin") != {"panda-suite": "bin/panda-suite.js"}
            or cli.is_symlink() or not cli.is_file() or not cli.stat().st_mode & 0o100
            or not cli.read_bytes().startswith(b"#!/usr/bin/env node\n")):
        errors.append("missing or invalid npm command")
    manifests = {}
    for path in MANIFESTS:
        file = root / path
        doc = read_json(file)

        def project(record, fields):
            for key, value in fields.items():
                if record.get(key) != value:
                    if write:
                        record[key] = value
                    else:
                        errors.append(
                            f"{path}: {key} expected {value!r}, got {record.get(key)!r}"
                        )

        if "marketplace" in path:
            project(doc, dict(name=suite["name"]))
            if (not isinstance(doc.get("plugins"), list) or len(doc["plugins"]) != 1
                    or not isinstance(doc["plugins"][0], dict)):
                errors.append(f"{path}: stale plugin inventory")
                continue
            fields = dict(name=suite["name"])
            if path.startswith(".claude"):
                fields.update(source="./", description=rules["marketplace_description"])
            else:
                fields.update(source=dict(source="local", path="./"))
            project(doc["plugins"][0], fields)
        else:
            project(doc, identity)
            if path == "plugin.json":
                project(doc, dict(license=rules["notices"]))
        try:
            check_manifest(path, doc)
        except (KeyError, ValueError) as exc:
            errors.append(f"{path}: {exc}")
        manifests[path] = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    if errors:
        return errors
    if write:
        for path, content in manifests.items():
            (root / path).write_text(content)
    if inventory(root) != read_json(root / "bin/skill-inventory.json"):
        errors.append("bin/skill-inventory.json: package files drift")
    if "Panda Debugger" not in (root / "SOURCE_NOTICES.md").read_text():
        errors.append("Debugger notice missing")
    projection = contract(root)
    generated = {
        **projections(root),
        "bin/skill-contract.json": projection,
        "bin/contract-checks.js": bound_checker(root, projection),
        rules["invocation"]: matrix(catalog),
        "bin/public-catalog.json": json.dumps(
            public_catalog(root), indent=2, ensure_ascii=False
        )
        + "\n",
    }
    terms = read_json(root / "contracts/capabilities.json")
    if not isinstance(terms, dict) or set(terms) != set(catalog):
        return errors + ["Stale capability owners"]
    for name, words in terms.items():
        if (not isinstance(words, list)
                or not all(isinstance(w, str) and w and w == w.strip().lower() for w in words)
                or len(set(words)) != len(words)
                or not all(any(re.search(pattern, w) for w in words)
                           for pattern in ("[a-z]", "[ก-๙]"))):
            return errors + [f"{name}: expected unique English and Thai intents"]
    index = json.dumps({
        "contract": hashlib.sha256(projection.encode()).hexdigest(),
        "terms": terms,
    }, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
    generated["bin/capabilities.json"] = index
    source = "bin/discovery.js"
    generated[source], count = re.subn(
        r"^const indexDigest = '[a-f0-9]{64}';$",
        f"const indexDigest = '{hashlib.sha256(index.encode()).hexdigest()}';",
        (root / source).read_text(), flags=re.MULTILINE,
    )
    if count != 1:
        return errors + ["Missing discovery index binding"]
    table = ["| Name | Tier | Primary profile | Mode | Entry |", "| --- | --- | --- | --- | --- |"]
    for name, entry in catalog.items():
        meta = entry["metadata"]
        table.append(
            f"| {name} | {entry['tier']} | {meta['profile']} | {meta['invocation_mode']} | [SKILL.md](../skills/{name}/SKILL.md) |"
        )
    path = "docs/skill-catalog.md"
    content = (root / path).read_text()
    start, end = "<!-- catalog:start -->", "<!-- catalog:end -->"
    header, _, tail = content.partition(start)
    generated[path] = (
        header.rstrip()
        + "\n\n"
        + start
        + "\n"
        + "\n".join(table)
        + "\n"
        + end
        + tail.partition(end)[2].rstrip()
        + "\n"
    )
    for path, content in generated.items():
        file = root / path
        if write:
            file.write_text(content)
        elif not file.exists() or file.read_text() != content:
            errors.append(f"{path}: stale generated projection")
    for path in ("README.md", "README.th.md"):
        content = (root / path).read_text()
        if write:
            content = re.sub(
                r"(?m)^((?:Version|เวอร์ชัน) )\*\*\d+\.\d+\.\d+\*\* · \d+ ",
                lambda match: f"{match[1]}**{suite['version']}** · {len(catalog)} ",
                content,
            )
            (root / path).write_text(content)
        errors.extend(docs_errors(path, content))
        label = "Version" if path == "README.md" else "เวอร์ชัน"
        if not any(line.startswith(f"{label} **{suite['version']}** · {len(catalog)} ")
                   for line in content.splitlines()):
            errors.append(f"{path}: version or count")
    errors.extend(guidance_errors(root, catalog))
    site = (root / "site/index.md").read_text()
    for item in (
        "{{skill_count}}",
        "{{version}}",
        "invocation-matrix.html",
        "--profile",
        "--dry-run",
        "rollback",
        "doctor",
    ):
        if item not in site:
            errors.append(f"site/index.md: missing {item}")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    errors = parity(write=parser.parse_args().write)
    if errors:
        raise SystemExit("\n".join(errors))
    print("Catalog, notices, manifests and package inventory agree")
