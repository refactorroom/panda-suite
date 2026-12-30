"""Read-only validation. All imports except the stdlib come from the selected bundle."""

import hashlib
import json
import platform
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE / "deps"), str(HERE)]
from scripts.catalog import read_json, unique
from scripts.checkpoint import BINDINGS_REQUIRED, validate_checkpoint
from scripts.validate_plan_dag import safe, parse_plan, trusted_root, validate_graph, PlanIssue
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


def probe():
    """Exercise bundled readers only. No user paths, commands or project imports."""
    info = read_json(HERE / "runtime.json")
    target = {("darwin", "arm64"): "darwin-arm64", ("linux", "x86_64"): "linux-x64"}
    if (target.get((sys.platform, platform.machine())) != info["platform"]
            or platform.python_version() != info["python"]):
        raise ValueError("runtime identity mismatch")
    task = dict(id="T", title="Check", depends_on=[], owns_paths=[], read_paths=[],
                acceptance=["A"], verify_cmd="check", size="S", risk="low",
                scope="Check", shared_mutable_state=[],
                acceptance_check=dict(kind="command", command="check"))
    graph = dict(schema_version=2, plan_id="probe", integration_cmd="check", tasks=[task])
    parent = dict(access="read-only", read_paths=["example"], owns_paths=[],
                  step_worker=False, final_reviewer=False, max_tokens=400, max_turns=1)
    brief = dict(schema_version=2, goal="Check", role="review", done_check="Report",
                 non_goals=["Edits"], principles=["P1"], escalation="Stop",
                 constraints=["Read only"], file_pointers=["example"],
                 evidence=["commands-and-exits", "file-lines", "unknowns"],
                 stop_conditions=["budget", "scope-change", "missing-input", "denial"],
                 **{k: v for k, v in parent.items() if k not in {"step_worker", "final_reviewer"}})
    if (validate_graph(graph, root=HERE) or not validate_graph(dict(graph, tasks=[]), root=HERE)
            or validate_worker_input(json.dumps(brief), parent, root=HERE)
            or not validate_worker_input(json.dumps(dict(brief, max_turns=2)), parent, root=HERE)
            or not validate_checkpoint({}, b"", HERE)):
        raise ValueError("unexpected reader verdict")
    payload = json.dumps([info["dependencies"], info["readers"]], separators=(",", ":"))
    return "ok", dict(version=info["version"], platform=info["platform"],
                      readerDigest=hashlib.sha256(payload.encode()).hexdigest(),
                      artifacts=dict(plan=[1, 2], worker=[1, 2], checkpoint=[1]))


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
            if record.get("plan_hash") != hashlib.sha256(content).hexdigest():
                raise ValueError("plan digest mismatch")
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


if __name__ == "__main__":
    diagnostics = []
    try:
        status, data = probe() if sys.argv[1:] == ["probe"] else validate(*sys.argv[1:])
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
