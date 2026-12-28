"""Check a rendered delegation against current authority, before dispatch."""

import json
import re
import warnings
from pathlib import PurePosixPath

import jsonschema

if __package__:
    from .catalog import ROOT, read_json, unique
    from .check_budgets import estimate
    from .validate_plan_dag import safe, trusted_root
else:
    from catalog import ROOT, read_json, unique
    from check_budgets import estimate
    from validate_plan_dag import safe, trusted_root


# Require single-line summaries. Recognize common pasted traces and code even
# when flattened. This is a format check, not a classifier for arbitrary prose.
DUMP = re.compile(
    r"\x60{3}|~~~|Traceback \(most recent call last\)|diff --git |"
    r'["\'](?:level|severity)["\']\s*:\s*["\'](?i:ERROR|INFO|WARN|DEBUG|TRACE|FATAL)|'
    r"\[\d{1,2}/[A-Za-z]{3}/\d{4}:\d\d:\d\d:\d\d [+-]\d{4}\]|"
    r"(?:^|\s)(?:\[?\d{4}-\d\d-\d\d[T ]\d\d:\d\d|"
    r"(?:\[(?i:debug|info|warn|warning|error|fatal|trace)\]|(?:DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|TRACE)[: ])|"
    r"(?:async +)?(?:def|class|function) +\w+.*[:{]|(?:const|let|var) +\w+\s*=)",
)


def _check(brief, parent, *, root):
    version = brief.get("schema_version") if isinstance(brief, dict) else None
    if type(version) is not int or version not in (1, 2):
        return ["unsupported worker schema version"]
    filename = "worker.schema.json" if version == 1 else "worker-v2.schema.json"
    schema = read_json(ROOT / "tests/schemas" / filename)
    if not jsonschema.Draft202012Validator(schema).is_valid(brief):
        return ["invalid worker fields"]
    if version == 2:
        summaries = [
            brief["goal"], brief["done_check"], brief["escalation"],
            *brief["constraints"], *brief["non_goals"],
        ]
        if any(not text.isprintable() or DUMP.search(text) for text in summaries):
            return ["use summaries and file pointers"]
        if brief["role"] == "review" and brief["access"] != "read-only":
            return ["review must be read-only"]
    errors = []
    for field in ("max_tokens", "max_turns"):
        if type(brief[field]) is not int or brief[field] > parent[field]:
            errors.append(field)
    if parent["step_worker"]:
        errors.append("no recursive dispatch")
    if brief["access"] == "write" and (parent["access"] != "write" or parent["final_reviewer"]):
        errors.append("write denied")
    for key in ("read_paths", "owns_paths", "file_pointers"):
        allowed = brief["read_paths"] if key == "file_pointers" else parent[key]
        for path in brief.get(key, []):
            if not _safe_path(path, root) or not any(
                PurePosixPath(path).is_relative_to(p) for p in allowed
            ):
                return ["invalid scope"]
    return errors


def _safe_path(path, root):
    try:
        return isinstance(path, str) and path.isprintable() and bool(path.strip()) and safe(path, root)
    except (OSError, ValueError, RuntimeError):
        return False


def validate_brief(brief, parent, rendered):
    """Compatibility helper for callers with a parsed v1 example and its rendering."""
    try:
        if json.loads(rendered, object_pairs_hook=unique) != brief:
            return ["rendered mismatch"]
    except (TypeError, ValueError, RecursionError):
        return ["invalid rendering"]
    if isinstance(parent, dict) and isinstance(brief, dict) and brief.get("schema_version") == 1:
        parent = {"step_worker": False, "final_reviewer": False, **parent}
    return validate_worker_input(rendered, parent, root=ROOT)


def validate_worker_input(rendered, parent, *, root):
    if not trusted_root(root) or not isinstance(parent, dict):
        return ["missing parent context"]
    if (
        parent.get("access") not in ("write", "read-only")
        or any(type(parent.get(k)) is not bool for k in ("step_worker", "final_reviewer"))
        or any(type(parent.get(k)) is not int or parent[k] < 1 for k in ("max_tokens", "max_turns"))
    ):
        return ["invalid authority"]
    for key in ("read_paths", "owns_paths"):
        paths = parent.get(key)
        if (
            not isinstance(paths, list)
            or any(not _safe_path(p, root) for p in paths)
            or len(set(paths)) != len(paths)
            or (key == "read_paths" and not paths)
            or (key == "owns_paths" and paths and parent["access"] == "read-only")
        ):
            return ["invalid scope"]
    if not isinstance(rendered, str):
        return ["invalid rendering"]
    size = estimate(rendered)
    if size > 500:
        return ["brief too large"]
    if size > 350:
        warnings.warn("Brief exceeds 350 estimated tokens", stacklevel=2)
    try:
        brief = json.loads(rendered, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return ["invalid rendering"]
    return _check(brief, parent, root=root)
