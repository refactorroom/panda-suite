"""Check a rendered delegation against current authority, before dispatch."""

import json
from pathlib import PurePosixPath

import jsonschema

if __package__:
    from .catalog import ROOT, read_json, unique
    from .check_budgets import estimate
else:
    from catalog import ROOT, read_json, unique
    from check_budgets import estimate


def validate_brief(brief, parent, rendered):
    schema = read_json(ROOT / "tests/schemas/worker.schema.json")
    errors = [e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(brief)]
    if errors:
        return errors
    try:
        if json.loads(rendered, object_pairs_hook=unique) != brief:
            errors.append("rendered mismatch")
    except ValueError:
        errors.append("invalid rendering")
    if 350 < estimate(rendered) <= 500:
        import warnings

        warnings.warn("Brief exceeds 350 estimated tokens", stacklevel=2)
    if estimate(rendered) > 500:
        errors.append("brief too large")
    for field in ("max_tokens", "max_turns"):
        if brief[field] > parent[field]:
            errors.append(field)
    if parent.get("step_worker"):
        errors.append("no recursive dispatch")
    if brief["access"] == "write" and (parent["access"] != "write" or parent.get("final_reviewer")):
        errors.append("write denied")
    for key in ("read_paths", "owns_paths"):
        for path in brief[key]:
            if (
                "\\" in path
                or ":" in path
                or any(c in path for c in "*?[]")
                or any(x in ("", ".", "..") for x in path.split("/"))
                or not any(PurePosixPath(path).is_relative_to(p) for p in parent[key])
            ):
                errors.append("scope: " + path)
    return errors
