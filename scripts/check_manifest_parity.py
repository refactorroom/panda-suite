"""Verify surface-specific projections. Only generated fields are writable."""

import argparse
import json

if __package__:
    from .catalog import ROOT, matrix, read_json, resolve_catalog
    from .export_catalog import public_catalog
    from .package_inventory import inventory
else:
    from catalog import ROOT, matrix, read_json, resolve_catalog
    from export_catalog import public_catalog
    from package_inventory import inventory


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


def parity(root=ROOT, write=False):
    errors = []
    suite = read_json(root / "package.json")
    rules = read_json(root / "contracts/surfaces.json")
    catalog = resolve_catalog(root)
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
    if not {"profiles.json", "bin", "skills", "SOURCE_NOTICES.md", "LICENSE"} <= set(
        suite["files"]
    ):
        errors.append("package files missing")
    for path in (
        "plugin.json",
        ".claude-plugin/plugin.json",
        ".agents/plugins/marketplace.json",
        ".claude-plugin/marketplace.json",
    ):
        file = root / path
        doc = read_json(file)

        def project(record, fields):
            for key, value in fields.items():
                if record.get(key) != value:
                    if write:
                        record[key] = value
                    else:
                        errors.append(f"{path}: {key} expected {value!r}, got {record.get(key)!r}")

        if "marketplace" in path:
            project(doc, dict(name=suite["name"]))
            if len(doc["plugins"]) != 1:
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
            if doc.get("skills", "./skills/") not in ("./skills/", ["./skills/"]):
                errors.append(f"{path}: skills path")
        if any(
            key in doc
            for key in ["invocation_mode", "disable-model-invocation", "profile", "token_budget"]
        ):
            errors.append(f"{path}: unsupported routing metadata")
        if write:
            file.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
    if inventory(root) != read_json(root / "bin/skill-inventory.json"):
        errors.append("bin/skill-inventory.json: package files drift")
    if "Panda Debugger" not in (root / "SOURCE_NOTICES.md").read_text():
        errors.append("Debugger notice missing")
    generated = {
        rules["invocation"]: matrix(catalog),
        "bin/public-catalog.json": json.dumps(public_catalog(root), indent=2, ensure_ascii=False)
        + "\n",
    }
    table = ["| Name | Primary profile | Mode | Entry |", "| --- | --- | --- | --- |"]
    for name, entry in catalog.items():
        meta = entry["metadata"]
        table.append(
            f"| {name} | {meta['profile']} | {meta['invocation_mode']} | [SKILL.md](../skills/{name}/SKILL.md) |"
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
        errors.extend(docs_errors(path, content))
        if f"**{suite['version']}** · {len(catalog)} " not in content:
            errors.append(f"{path}: version or count")
        for name in catalog:
            if name not in content:
                errors.append(f"{path}: missing {name}")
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
