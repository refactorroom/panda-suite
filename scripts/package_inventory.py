"""Build trusted pack-time file inventories from complete skill sources."""

import json
from hashlib import sha256

import yaml

if __package__:
    from .catalog import ROOT, Loader, resolve_catalog
else:
    from catalog import ROOT, Loader, resolve_catalog


def inventory(root=ROOT):
    result = {}
    for entry in sorted(root.glob("skills/*/SKILL.md")):
        folder = entry.parent
        files = {}
        for p in sorted(folder.rglob("*")):
            if p.is_symlink():
                raise ValueError(p)
            if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store":
                files[p.relative_to(folder).as_posix()] = sha256(
                    p.read_bytes()
                ).hexdigest()
        result[folder.name] = files
    return result


def policy_errors(root, catalog):
    errors = []
    for name, entry in catalog.items():
        expected = entry["metadata"]["invocation_mode"] != "user-only"
        file = root / "skills" / name / "agents/openai.yaml"
        field = "allow_implicit_invocation"
        if any(
            p.is_symlink()
            for p in (file, file.parent, file.parent.parent, root / "skills")
        ):
            actual = "symlink"
        elif not file.exists():
            if expected:
                continue
            actual = "missing"
        else:
            try:
                doc = yaml.load(file.read_text(encoding="utf-8"), Loader)
                policy = doc.get("policy", {}) if isinstance(doc, dict) else None
                if not isinstance(policy, dict):
                    actual = "invalid mapping"
                elif field not in policy:
                    if expected:
                        continue
                    actual = "missing"
                elif (policy[field] is expected and
                      f"  {field}: {str(expected).lower()}" in file.read_text().splitlines()):
                    continue
                else:
                    actual = type(policy[field]).__name__
            except (OSError, ValueError, TypeError, yaml.YAMLError):
                actual = "invalid YAML"
        errors.append(
            f"POLICY: {file.relative_to(root)}: policy.{field} expected {expected}, got {actual}"
        )
    return errors


def write_inventory(root=ROOT):
    if __package__:
        from .composition import bound_checker, contract
    else:
        from composition import bound_checker, contract
    projection = contract(root)
    (root / "bin/contract-checks.js").write_text(bound_checker(root, projection))
    (root / "bin/skill-contract.json").write_text(projection)
    (root / "bin/skill-inventory.json").write_text(
        json.dumps(inventory(root), indent=2) + "\n"
    )


if __name__ == "__main__":
    write_inventory()
