"""Resolve a validated v2 worker's preferences without invoking a host."""

import json

from .catalog import ROOT, read_json
from .validate_worker import validate_worker_input

REASONING = ("small", "medium", "large", "unlimited")


def _hint(value):
    return isinstance(value, str) and value.isprintable() and bool(value.strip())


def validate_roles(roles):
    """Check a complete roles mapping, including entries unrelated to this dispatch."""
    schema = read_json(ROOT / "tests/schemas/worker-v2.schema.json")
    names = schema["properties"]["role"]["enum"]
    if not isinstance(roles, dict):
        raise ValueError("expected a role mapping")
    for role, entry in roles.items():
        if (
            role not in names
            or not isinstance(entry, dict)
            or entry.keys() - {"reasoning", "model"}
            or entry.get("reasoning") not in REASONING
            or ("model" in entry and not _hint(entry["model"]))
        ):
            raise ValueError("invalid role preference")


def resolve_worker(rendered, parent, *, root, project=None, user=None, host=None):
    """Return advisory settings only. User entries replace whole project entries.

    The caller supplies trusted host allowlists for this dispatch. Missing or
    unsupported controls use host defaults, whose actual values are unknown.
    Never forward None as a selection or treat a model hint as a grant.
    """
    errors = validate_worker_input(rendered, parent, root=root)
    if errors:
        raise ValueError(errors)
    brief = json.loads(rendered)
    if brief["schema_version"] != 2:
        raise ValueError("role preferences require a v2 brief")
    role = brief["role"]
    source, requested = "host", {}
    for name, roles in (("project", project), ("user", user)):
        if roles is not None:
            validate_roles(roles)
            if role in roles:
                source, requested = name, dict(roles[role])

    effective = {}
    reasons = {}
    for key in ("reasoning", "model"):
        allowed = host.get(key) if isinstance(host, dict) else None
        value = requested.get(key)
        if value is None:
            reasons[key] = "no preference, use host default"
        elif not isinstance(allowed, list) or value not in allowed:
            reasons[key] = "selection unavailable, use host default"
        else:
            effective[key] = value
            continue
        effective[key] = None
    return dict(
        role=role, source=source, requested=requested, effective=effective, reasons=reasons,
        max_tokens=brief["max_tokens"], max_turns=brief["max_turns"],
    )
