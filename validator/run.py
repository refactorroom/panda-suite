"""Read-only validation. All imports except the stdlib come from the selected bundle."""

import json
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE / "deps"), str(HERE)]
from scripts.catalog import read_json
from scripts.checkpoint import validate_checkpoint
from scripts.validate_plan_dag import safe, parse_plan, trusted_root, PlanIssue
from scripts.validate_worker import validate_worker_input


def validate(kind, project, file, context):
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
        parse_plan(content.decode(), root=root)
        errors = validate_checkpoint(record, content, root)
    elif kind == "worker":
        with warnings.catch_warnings(record=True) as notices:
            warnings.simplefilter("always")
            errors = validate_worker_input(item.read_bytes().decode(), read_json(other), root=root)
        if not errors and notices:
            return "ok", {"budget_warning": True}
    else:
        raise ValueError("unsupported validation")
    if errors:
        raise ValueError("artifact mismatch")
    return "ok", {}


if __name__ == "__main__":
    diagnostics = []
    try:
        status, data = validate(*sys.argv[1:])
    except PlanIssue as error:
        status, data = "invalid", {}
        diagnostics.append(error.diagnostic)
    except OSError:
        status, data = "error", {}
    except (ValueError, RecursionError):
        status, data = "invalid", {}
    print(json.dumps(dict(status=status, data=data, diagnostics=diagnostics)))
