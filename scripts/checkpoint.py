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
    from .validate_plan_dag import frontier, parse_plan, resolve_resources, safe, validate_graph
else:
    from catalog import ROOT, digest, read_json
    from validate_plan_dag import frontier, parse_plan, resolve_resources, safe, validate_graph


def compatible_batch(graph, completed, batch):
    """Replay admission for exactly these members with their current resource bindings."""
    if not batch:
        return True
    withheld = {t["id"] for t in graph["tasks"]} - batch - completed
    return set(frontier(graph, completed - batch, (), withheld, len(batch))) == batch


def validate_checkpoint(record, plan_bytes, root, *, aliases=None):
    """Bind exact saved bytes to a validated graph before applying trusted project aliases."""
    schema = read_json(ROOT / "tests/schemas/checkpoint.schema.json")
    errors = [e.message for e in jsonschema.Draft202012Validator(schema).iter_errors(record)]
    if errors:
        return errors
    if hashlib.sha256(plan_bytes).hexdigest() != record["plan_hash"]:
        return ["plan digest mismatch"]
    try:
        graph = parse_plan(plan_bytes.decode(), root=root)
    except ValueError as error:
        return [str(error)]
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
    revisions = {}
    for e in record["evidence"]:
        k = e["task"]
        if k not in tasks or e["criterion"] not in tasks[k]["acceptance"] + ["integration"]:
            errors.append("unknown evidence")
        if (k, e["criterion"]) in proof:
            errors.append(f"{k}: ambiguous criterion evidence")
        proof[k, e["criterion"]] = e["result"]
        revisions.setdefault(k, set()).add(e["revision"])
    if graph["schema_version"] == 2:
        if aliases is not None:
            try:
                graph = resolve_resources(graph, aliases)
            except ValueError as error:
                return [str(error)]
        # A checkpoint describes one joint batch. Never silently shrink its membership.
        integrated = {task for task, criterion in proof if criterion == "integration"}
        if integrated - joint:
            errors.append("integration evidence outside joint batch")
        completed = set(record["completed"])
        for batch in (joint & completed, set(record["in_progress"])):
            if not compatible_batch(graph, completed, batch):
                errors.append("incompatible batch or missing predecessor")
    if joint.intersection(record["completed"]):
        if not joint.issubset(record["completed"]):
            errors.append("incomplete joint batch")
        if len({r for k in joint for r in revisions.get(k, ())}) != 1:
            errors.append("joint tasks must share a combined revision")
    for k in record["completed"]:
        if k in joint and len(revisions.get(k, set())) != 1:
            errors.append(f"{k}: integration revision mismatch")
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
    """Recheck a validated checkpoint against independent present-day evidence.

    For v2 supply the graph resolved with current project aliases, actual
    joint_tasks, integration_revision and fresh pass IDs. Admission still requires a live frontier with current caller blocks.
    """
    graph = current["graph"]
    deps = {t["id"]: set(t["depends_on"]) for t in graph["tasks"]}
    done = set(record["completed"])
    eligible = done & set(current["passes"]) & deps.keys()
    if (
        current.get("project_verified") is not True
        or current.get("scope_verified") is not True
        or any(
            record[k] != current[k]
            for k in ("plan_hash", "base_revision", "decisions", "modified_files")
        )
    ):
        eligible.clear()
    joint = set(record.get("joint_tasks", []))
    if graph["schema_version"] == 2:
        observed = set(current.get("joint_tasks", ()))
        revisions = {e["revision"] for e in record["evidence"] if e["task"] in joint}
        if (observed != joint or not compatible_batch(graph, done, joint)
                or (joint and revisions != {current.get("integration_revision")})):
            eligible -= joint | observed
    eligible -= set(current.get("blocked", []))
    while True:
        prior = eligible.copy()
        if not joint <= eligible.intersection(current.get("integration_passes", [])):
            eligible -= joint
        eligible = {k for k in eligible if deps[k] <= eligible}
        if prior == eligible:
            break
    blocked = (set(record["blocked"]) | set(current.get("blocked", []))) & deps.keys()
    return sorted(deps.keys() - eligible - blocked), sorted(done - eligible), sorted(blocked)


def review_trace(record, current):
    pending, reopened, blocked = reconcile(record, current)
    links = current.get("links") or []
    trace = []
    for task in current["graph"]["tasks"]:
        for criterion in task["acceptance"] + (
            ["integration"] if task["id"] in record.get("joint_tasks", []) else []
        ):
            key = dict(plan_hash=record["plan_hash"], task=task["id"], criterion=criterion)
            linked = [link for link in links if all(link.get(k) == v for k, v in key.items())]
            evidence = [
                entry
                for entry in record["evidence"]
                if entry["task"] == key["task"] and entry["criterion"] == criterion
            ]
            trace.append(
                dict(
                    **key,
                    links=linked or None,
                    evidence=evidence or None,
                    current=task["id"] not in pending + reopened + blocked,
                )
            )
    return dict(
        trace=trace,
        plan_hash=record["plan_hash"],
        decisions=record["decisions"],
        links=current.get("links"),
        files=record["modified_files"],
        evidence=record["evidence"],
        pending=pending,
        reopened=reopened,
        blocked=blocked,
        review=record["review"],
        findings=current.get("findings"),
        approvals=current.get("approvals"),
        last_check_complete=(record["last_check"] or {}).get("exit") is not None,
    )


def save(record, plan_bytes, root, *, authorized=False, redacted=False, aliases=None):
    if not authorized or not redacted or not root.is_absolute() or root.resolve() != root:
        raise PermissionError("confirmed root, permission and redaction required")
    record = dict(record, snapshot_id="s" + secrets.token_hex(16))
    errors = validate_checkpoint(record, plan_bytes, root, aliases=aliases)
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
