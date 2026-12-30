"""Read-only validation. All imports except the stdlib come from the selected bundle."""

import hashlib
import json
import platform
import sys
import warnings
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE / "deps"), str(HERE)]
from scripts.catalog import read_json, unique
from scripts.checkpoint import BINDINGS_REQUIRED, validate_checkpoint
from scripts.validate_plan_dag import safe, parse_plan, trusted_root, PlanIssue
from scripts.validate_worker import validate_worker_input
from scripts.worker_roles import resolve_worker


class Outcome(ValueError):
    """A typed result other than a plain invalid artifact."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.diagnostic = dict(code=code, severity="error", message=message)


def read_aliases(path, content):
    """Read fresh resource bindings tied to these exact plan bytes."""
    context = read_json(path)
    if (
        not isinstance(context, dict)
        or set(context) != {"schema_version", "plan_hash", "aliases"}
        or type(context["schema_version"]) is not int
        or context["schema_version"] != 1
        or context["plan_hash"] != hashlib.sha256(content).hexdigest()
        or not isinstance(context["aliases"], dict)
    ):
        raise ValueError("invalid bindings")
    return context["aliases"]


def validate(kind, project, file, context, bindings=None):
    root = Path(project)

    def artifact(name):
        if not safe(name, root):
            raise ValueError("unsafe path")
        path = root / name
        if path.exists() and not path.is_file():
            raise ValueError("not a regular file")
        return path

    if not trusted_root(root) or str(root) != project:
        raise ValueError("invalid root")
    if bindings is not None and kind != "checkpoint":
        raise Outcome("error", "USAGE", "Bindings apply only to a checkpoint with a v2 plan.")
    item = artifact(file)
    if kind == "plan":
        graph = parse_plan(item.read_text(), root=root)
        return (
            ("ok", dict(plan_id=graph["plan_id"], tasks=len(graph["tasks"])))
            if graph
            else ("legacy_sequential", {})
        )
    other = artifact(context)
    if kind == "checkpoint":
        record = read_json(item)
        if not isinstance(record, dict) or record.get("plan_path") != context:
            raise ValueError("plan path mismatch")
        content = other.read_bytes()
        # Preserve safe task-specific plan diagnostics across the checkpoint boundary.
        graph = parse_plan(content.decode(), root=root)
        aliases = None
        if bindings is not None:
            if not graph or graph["schema_version"] != 2:
                raise Outcome("error", "USAGE", "Bindings apply only to a checkpoint with a v2 plan.")
            aliases = read_aliases(artifact(bindings), content)
        errors = validate_checkpoint(record, content, root, aliases=aliases)
        if errors == [BINDINGS_REQUIRED]:
            raise Outcome("unavailable", "BINDINGS_REQUIRED",
                          "Supply current bindings with --bindings. Withhold joint credit until then.")
    elif kind == "worker":
        with warnings.catch_warnings(record=True) as notices:
            warnings.simplefilter("always")
            rendered = item.read_bytes().decode()
            parent = read_json(other)
            brief = json.loads(rendered, object_pairs_hook=unique)
            if isinstance(brief, dict) and brief.get("schema_version") == 2 and isinstance(parent, dict):
                data = resolve_worker(
                    rendered, parent, root=root, project=parent.get("project_roles"),
                    user=parent.get("user_roles"), host=parent.get("host_controls"),
                )
            else:
                if validate_worker_input(rendered, parent, root=root):
                    raise ValueError("invalid worker")
                data = {}
        if notices:
            data["budget_warning"] = True
        return "ok", data
    else:
        raise ValueError("unsupported validation")
    if errors:
        raise ValueError("artifact mismatch")
    return "ok", {}


def controls():
    """Check every reader version on fixed examples. Raise if any verdict is wrong."""
    task = dict(id="T1", title="Read the receipt", depends_on=[], owns_paths=["probe/a"],
                read_paths=[], acceptance=["A1"], verify_cmd="touch untrusted", size="S", risk="low")
    contract = dict(scope="Read one receipt.", shared_mutable_state=[],
                    acceptance_check=dict(kind="command", command="touch untrusted"))
    stops = ["budget", "scope-change", "missing-input", "denial"]
    brief = dict(non_goals=["Edits"], access="read-only", read_paths=["probe"], owns_paths=[],
                 principles=["P1"], evidence=["commands-and-exits", "file-lines", "unknowns"],
                 max_tokens=100, max_turns=1, escalation="Return the blocker")
    legacy = dict(objective="Read the receipt", stop_on=stops)
    current = dict(role="review", goal="Read the receipt", constraints=["Read only"],
                   file_pointers=["probe/a"], done_check="Return findings", stop_conditions=stops)
    parent = dict(access="read-only", read_paths=["probe"], owns_paths=[], max_tokens=100,
                  max_turns=1, step_worker=False, final_reviewer=True)

    def text(graph):
        return ("- [ ] T1 \u2014 Read the receipt\n  A1\n\n## Task graph\n```json\n"
                + json.dumps(graph) + "\n```\n")

    def accepts(call, *args, **kwargs):
        try:
            return call(*args, **kwargs) is not None
        except ValueError:
            return False

    verdicts = []
    for number, extra, more in ((1, {}, legacy), (2, contract, current)):
        graph = dict(schema_version=number, plan_id="probe", integration_cmd="touch untrusted",
                     tasks=[dict(task, **extra)])
        cyclic = dict(graph, tasks=[dict(graph["tasks"][0], depends_on=["T1"])])
        for sample, expected in ((graph, True), (dict(graph, approved=True), False), (cyclic, False)):
            verdicts.append(accepts(parse_plan, text(sample), root=HERE) is expected)
        worker = dict(schema_version=number, **brief, **more)
        for sample, expected in ((worker, True), (dict(worker, approved=True), False),
                                 (dict(worker, max_tokens=101), False)):
            errors = validate_worker_input(json.dumps(sample), parent, root=HERE)
            verdicts.append((not errors) is expected)
            if number == 2:
                verdicts.append(accepts(resolve_worker, json.dumps(sample), parent, root=HERE) is expected)
        content = text(graph).encode()
        record = dict(
            schema_version=1, plan_id="probe", plan_path="absent-probe-plan.md", base_revision=None,
            plan_hash=hashlib.sha256(content).hexdigest(), snapshot_id="probe", completed=["T1"],
            in_progress=[], blocked=[], modified_files=[], decisions=[], blockers={},
            evidence=[dict(task="T1", criterion="A1", result="pass", revision="probe", location="probe")],
            last_check=dict(command="touch untrusted", exit=None, revision="probe"),
            resume_prompt="touch untrusted", review="pending",
        )
        # The plan exists only in memory, so its missing file is the one permitted finding.
        missing = ["untrusted plan path"]
        for sample, expected in ((record, True), (dict(record, approved=True), False),
                                 (dict(record, evidence=[]), False)):
            verdicts.append((validate_checkpoint(sample, content, HERE) == missing) is expected)
    if not all(verdicts):
        raise RuntimeError("wrong control verdict")


def probe():
    """Prove these imports and readers work here, then report the exact runtime identity."""
    controls()
    info = read_json(HERE / "runtime.json")
    readers = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in info["readers"]}
    pins = {name: version(name) for name in info["dependencies"]}
    payload = json.dumps([pins, readers], separators=(",", ":")).encode()
    machine = {"x86_64": "x64"}.get(platform.machine(), platform.machine())
    return dict(
        version=info["version"], platform=f"{sys.platform}-{machine}",
        readerDigest=hashlib.sha256(payload).hexdigest(),
        artifacts=dict(plan=[1, 2], worker=[1, 2], checkpoint=[1]),
    )


if __name__ == "__main__":
    if sys.argv[1:] == ["probe"]:
        print(json.dumps(dict(status="ok", data=probe(), diagnostics=[])))
        sys.exit()
    diagnostics = []
    try:
        status, data = validate(*sys.argv[1:])
    except Outcome as error:
        status, data = error.status, {}
        diagnostics.append(error.diagnostic)
    except PlanIssue as error:
        status, data = "invalid", {}
        diagnostics.append(error.diagnostic)
    except OSError:
        status, data = "error", {}
    except (ValueError, RecursionError):
        status, data = "invalid", {}
    print(json.dumps(dict(status=status, data=data, diagnostics=diagnostics)))
