"""Local, explicitly authorized graph evidence. Never restores permissions."""

import hashlib
import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

import jsonschema

if __package__:
    from .catalog import ROOT, digest, read_json
    from .validate_plan_dag import parse_plan, safe, validate_graph
else:
    from catalog import ROOT, digest, read_json
    from validate_plan_dag import parse_plan, safe, validate_graph


def validate_checkpoint(record, plan_bytes, root):
    schema = read_json(ROOT / "tests/schemas/checkpoint.schema.json")
    errors = [e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(record)]
    if errors:
        return errors
    if hashlib.sha256(plan_bytes).hexdigest() != record["plan_hash"]:
        return ["plan digest mismatch"]
    graph = parse_plan(plan_bytes.decode().replace("\r\n", "\n"))
    if not graph or graph["plan_id"] != record["plan_id"] or validate_graph(graph, root):
        return ["plan mismatch"]
    plan = root / record["plan_path"]
    if not safe(record["plan_path"], root) or not plan.is_file() or plan.read_bytes() != plan_bytes:
        errors.append("untrusted plan path")
    tasks = {t["id"]: t for t in graph["tasks"]}
    ids = record["completed"] + record["blocked"] + record["in_progress"]
    if (
        len(ids) != len(set(ids))
        or set(ids) - tasks.keys()
        or set(record["blocked"]) != record["blockers"].keys()
    ):
        return ["inconsistent task states"]
    joint = set(record.get("joint_tasks", []))
    if joint - tasks.keys():
        errors.append("unknown joint task")
    proof = {}
    for e in record["evidence"]:
        k = e["task"]
        if k not in tasks or e["criterion"] not in tasks[k]["acceptance"] + ["integration"]:
            errors.append("unknown evidence")
        if (k, e["criterion"]) in proof:
            errors.append(f"{k}: ambiguous criterion evidence")
        proof[k, e["criterion"]] = e["result"]
    for k in record["completed"]:
        if (k in joint or (k, "integration") in proof) and proof.get((k, "integration")) != "pass":
            errors.append(f"{k}: missing or unsuccessful integration")
        if set(tasks[k]["depends_on"]) - set(record["completed"]):
            errors.append(f"{k}: missing predecessor")
        if any(proof.get((k, c)) != "pass" for c in tasks[k]["acceptance"]):
            errors.append(f"{k}: missing evidence")
    paths = set()
    for f in record["modified_files"]:
        p = f["path"]
        if p in paths or not safe(p, root):
            errors.append("invalid path")
            continue
        paths.add(p)
        path = root / p
        if (
            (f["before"] is None) != (f["kind"] == "added")
            or (f["after"] is None) != (f["kind"] == "deleted")
            or (f["after"] is None and path.exists())
            or (f["after"] is not None and (not path.is_file() or digest(path) != f["after"]))
        ):
            errors.append(f"stale file {p}")
    return errors


def reconcile(record, current):
    """current is independently verified graph, scope, decisions and fresh pass IDs."""
    graph = current["graph"]
    deps = {t["id"]: set(t["depends_on"]) for t in graph["tasks"]}
    done = set(record["completed"])
    eligible = done & set(current["passes"]) & deps.keys()
    if any(
        record[k] != current[k]
        for k in ("plan_hash", "base_revision", "decisions", "modified_files")
    ):
        eligible.clear()
    while any(deps[k] - eligible for k in eligible):
        eligible = {k for k in eligible if deps[k] <= eligible}
    blocked = set(record["blocked"]) & deps.keys()
    return sorted(deps.keys() - eligible - blocked), sorted(done - eligible), sorted(blocked)


def save(record, plan_bytes, root, *, authorized=False, redacted=False):
    if not authorized or not redacted or not root.is_absolute() or root.resolve() != root:
        raise PermissionError("confirmed root, permission and redaction required")
    record = dict(record, snapshot_id="s" + secrets.token_hex(16))
    errors = validate_checkpoint(record, plan_bytes, root)
    if errors:
        raise ValueError(errors)
    relative = f".panda-suite/checkpoints/{record['plan_id']}/{record['snapshot_id']}.json"
    if (
        not safe(relative, root)
        or subprocess.run(["git", "check-ignore", "-q", "--", relative], cwd=root).returncode
    ):
        raise PermissionError("private ignored storage required")
    folder = root
    for part in Path(relative).parts[:-1]:
        folder /= part
        folder.mkdir(mode=0o700, exist_ok=True)
        if folder.is_symlink() or folder.stat().st_mode & 0o077:
            raise PermissionError("unsafe snapshot directory")
    with tempfile.NamedTemporaryFile(dir=folder) as temp:
        temp.write(json.dumps(record, sort_keys=True).encode())
        temp.flush()
        os.fsync(temp.fileno())
        os.link(temp.name, root / relative)
    return root / relative
