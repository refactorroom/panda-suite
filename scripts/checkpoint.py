"""Local, explicitly authorized graph evidence. Never restores permissions."""

import hashlib
import json
import os
import re
import secrets
import subprocess
import tempfile
import unicodedata
from pathlib import Path

import jsonschema

if __package__:
    from .catalog import ROOT, digest, read_json
    from .validate_plan_dag import frontier, parse_plan, resolve_resources, safe, validate_graph
else:
    from catalog import ROOT, digest, read_json
    from validate_plan_dag import frontier, parse_plan, resolve_resources, safe, validate_graph


BINDINGS_REQUIRED = "resource bindings required for a joint or concurrent claim"


def compatible_batch(graph, completed, batch):
    """Replay admission for exactly these members with their current resource bindings."""
    if not batch:
        return True
    withheld = {t["id"] for t in graph["tasks"]} - batch - completed
    return set(frontier(graph, completed - batch, (), withheld, len(batch))) == batch


def binding_status(graph, record, aliases=None):
    """Say whether current bindings settle each claimed batch: ok, required or conflict.

    Call with a validated v2 graph. A malformed mapping raises ValueError. Batches of
    one need no binding. "required" means only an unresolved alias: handle is in the way.
    """
    graph = resolve_resources(graph, {} if aliases is None else aliases)
    completed = set(record["completed"])
    names = {name for task in graph["tasks"] for name in task["shared_mutable_state"]}
    unbound = {}
    for name in names:
        if name.startswith("alias:"):
            unbound[name] = "unbound:" + name
            # Never stand in for a real resource that already has this name.
            while unbound[name] in names:
                unbound[name] = "unbound:" + unbound[name]
    # If distinct resources would still clash, no binding can help.
    best = resolve_resources(graph, unbound)
    status = "ok"
    for batch in (set(record.get("joint_tasks", [])) & completed, set(record["in_progress"])):
        if not compatible_batch(best, completed, batch):
            return "conflict"
        if not compatible_batch(graph, completed, batch):
            status = "required"
    return status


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
    if graph["schema_version"] == 1 and aliases:
        errors.append("resource bindings need a v2 plan")
    if graph["schema_version"] == 2:
        try:
            status = binding_status(graph, record, aliases)
        except ValueError as error:
            return [str(error)]
        # A checkpoint describes one joint batch. Never silently shrink its membership.
        integrated = {task for task, criterion in proof if criterion == "integration"}
        if integrated - joint:
            errors.append("integration evidence outside joint batch")
        if status == "conflict":
            errors.append("incompatible batch or missing predecessor")
        elif status == "required":
            errors.append(BINDINGS_REQUIRED)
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


def _current_base(record, current):
    return (
        current.get("project_verified") is True
        and current.get("scope_verified") is True
        and all(
            record[k] == current[k]
            for k in ("plan_hash", "base_revision", "decisions", "modified_files")
        )
    )


def reconcile(record, current):
    """Recheck a validated checkpoint against independent present-day evidence.

    For v2 supply the graph resolved with current project aliases, actual
    joint_tasks, integration_revision and fresh pass IDs. Admission still requires a live frontier with current caller blocks.
    """
    graph = current["graph"]
    deps = {t["id"]: set(t["depends_on"]) for t in graph["tasks"]}
    done = set(record["completed"])
    eligible = done & set(current["passes"]) & deps.keys()
    if not _current_base(record, current):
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


def _text(value):
    return isinstance(value, str) and bool(value) and value == value.strip()


STAGES = ("specification", "quality")
# Least acceptable first. One adverse stage decides the combined verdict.
VERDICTS = ("BLOCKED", "CHANGES_REQUIRED", "SELF_REVIEW_ONLY", "PASS")


def _identity(name):
    """Compare host names without case or Unicode spelling differences."""
    folded = unicodedata.normalize("NFD", name).casefold()
    return unicodedata.normalize("NFC", folded)


def _delivery_gap(record, current, reopened):
    """Say why no review can describe the current delivery, or return None."""
    if not _current_base(record, current):
        return "base, plan, decisions, files, project or scope changed"
    if reopened:
        return "completed work reopened"
    if not isinstance(current.get("review_evidence"), dict):
        return "no current review evidence"
    target = current.get("review_target")
    build = target.get("build") if isinstance(target, dict) else None
    if (
        not isinstance(build, dict)
        or set(build) != {"revision", "artifact", "diff"}
        or not _text(build["revision"])
        or any(
            not isinstance(build[k], str) or not re.fullmatch("[a-f0-9]{64}", build[k])
            for k in ("artifact", "diff")
        )
        or not _text(target.get("scope"))
    ):
        return "delivered target not observed"
    return None


def _evidence_gap(current, review, stage=None):
    """Compare one review, or one ADLC stage of it, with the observed delivery."""
    target = current["review_target"]
    if not isinstance(review, dict):
        return "missing review"
    if (
        review.get("build") != target["build"]
        or review.get("scope") != target["scope"]
        or review.get("plan_hash") != current["plan_hash"]
        or "integration_revision" not in review
        or review["integration_revision"] != current.get("integration_revision")
    ):
        return "review covers another target"
    reviewer = target.get("reviewer")
    if isinstance(reviewer, dict):
        reviewer = reviewer.get(stage)
    if not _text(reviewer) or review.get("reviewer") != reviewer:
        return "reviewer identity unverified"
    order = target.get("checks_completed"), review.get("sequence")
    if any(type(n) is not int for n in order) or order[1] <= order[0]:
        return "review predates completed checks"
    if not _text(review.get("ref")):
        return "missing review reference"
    kind, verdict = review.get("review"), review.get("verdict")
    if kind == "self":
        return None if verdict == "SELF_REVIEW_ONLY" else "invalid self-review verdict"
    if kind != "independent" or verdict not in ("PASS", "CHANGES_REQUIRED", "BLOCKED"):
        return "unknown review class or verdict"
    contributors = target.get("contributors")
    if not isinstance(contributors, list) or not contributors or not all(map(_text, contributors)):
        return "role history unverified"
    if _identity(reviewer) in {_identity(name) for name in contributors}:
        return "reviewer took part in this change"
    if verdict == "PASS" and review.get("disposition") not in ("none", "resolved"):
        return "findings not resolved"
    return None


def _effective_review(record, current, reopened):
    # Only an explicit False or absence means ADLC is inactive.
    names = STAGES if current.get("adlc", False) is not False else (None,)
    gap, evidence, stages = _delivery_gap(record, current, reopened), current.get("review_evidence"), {}
    if not gap:
        rows = {name: evidence if name is None else evidence.get(name) for name in names}
        for name, row in rows.items():
            missing = _evidence_gap(current, row, name)
            if missing and not gap:
                gap = f"{name}: {missing}" if name else missing
            stages[name] = dict(
                review=None if missing else row["review"], verdict=None if missing else row["verdict"],
                ref=None if missing else row["ref"], reason=missing,
            )
    detail = stages if names == STAGES and stages else None
    if gap:
        saved = record["review"]
        return dict(review="pending" if saved == "independent" else saved, review_verdict=None,
                    review_ref=None, review_reason=gap, review_stages=detail)
    name = min(stages, key=lambda key: VERDICTS.index(stages[key]["verdict"]))
    verdict = stages[name]["verdict"]
    kinds = {row["review"] for row in stages.values()}
    return dict(
        review="self" if "self" in kinds else "independent",
        review_verdict=verdict,
        review_ref=stages[name]["ref"],
        review_reason=None if verdict == "PASS" else f"current {name or 'review'} verdict is {verdict}",
        review_stages=detail,
    )


def review_trace(record, current):
    """Derive a current trace from a validated record without changing it.

    historical_review is only what was saved. review, review_verdict, review_ref and
    review_reason describe the present, so a saved "independent" becomes "pending"
    unless current supplies both of these, observed separately by the coordinator:

    review_target: scope, build {revision, artifact, diff}, reviewer (host identity),
    contributors (every implementer and unit reviewer), checks_completed (ledger order).
    review_evidence: the same scope, build and reviewer, plan_hash,
    integration_revision, sequence (ledger order), review (independent or self),
    verdict, disposition (none, resolved or open) and ref.

    One review covers the whole change. An independent class is not a PASS, and a
    PASS is not acceptance while pending, reopened or blocked is non-empty.
    With current["adlc"] active, supply review_evidence as two such rows named
    specification and quality for the same delivery. One reviewer may cover both, or
    map review_target reviewer by stage. The least acceptable stage decides.
    """
    schema = read_json(ROOT / "tests/schemas/checkpoint.schema.json")
    if not jsonschema.Draft202012Validator(schema).is_valid(record):
        raise ValueError("invalid checkpoint")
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
        historical_review=record["review"],
        **_effective_review(record, current, reopened),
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
