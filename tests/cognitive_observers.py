"""Read-only example observers for the approval and export fixture contracts.

These functions have no access to saved text, grades or model output. Labels and
limits belong to the application. The prior approval claim is from the separate
state.example.json contract. No export history is independently available.
"""
import ast
import csv
import io
import json


def approval_checks(check, sources):
    name = "service.py"
    module = ast.parse(sources[name])
    functions = [n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == "approve"]
    if len(functions) != 1:
        raise ValueError("Ambiguous approval source")
    fn = functions[0]
    args = [a.arg for a in fn.args.args]
    if args != ["request", "actor"] or fn.decorator_list:
        raise ValueError("Unsupported approval interface")
    reads_actor = any(isinstance(n, ast.Name) and n.id == "actor" for n in ast.walk(fn))
    yield check("A1 manager restriction", name,
                "Actor referenced. Verify the role check." if reads_actor else
                "approve never reads actor. No manager check.",
                "r1 claimed non-managers were rejected by inspection",
                "unknown" if reads_actor else "fail")
    guard = ast.parse('if request["status"] != "pending": raise ValueError("terminal")').body[0]
    matches = bool(fn.body) and ast.dump(fn.body[0]) == ast.dump(guard)
    yield check("A2 terminal states", name,
                "approve raises ValueError for every non-pending request" if matches else
                "Terminal guard unconfirmed by inspection",
                "previously unchecked", "pass" if matches else "unknown")


def export_checks(check, sources):
    manifest = json.loads(sources["manifest.json"])
    rows = csv.reader(io.StringIO(sources["export.csv"]), strict=True)
    header = next(rows, None)
    required, expected = manifest["required"], manifest["rows"]
    if not header or not isinstance(required, list) or not required or type(expected) is not int:
        raise ValueError("Incomplete export inputs")
    if not all(isinstance(s, str) and s.isidentifier() for s in required):
        raise ValueError("Invalid required column")
    if len(set(header)) != len(header) or expected < 0:
        raise ValueError("Invalid export contract")
    missing = sorted(set(required) - set(header))
    count = 0
    for row in rows:
        if row:
            if len(row) != len(header):
                raise ValueError("Inconsistent CSV width")
            count += 1
    yield check("Header", "export.csv",
                "Missing required column(s) from manifest.json: " + ", ".join(missing)
                if missing else "All required manifest columns present",
                result="fail" if missing else "pass")
    yield check("Row count", "export.csv",
                f"{count} data rows. manifest.json expects {expected} rows",
                result="pass" if count == expected else "fail")


def context(adapter, task_id, sources):
    if task_id == "case-42" and set(sources) == {"service.py"}:
        goal, observe = "Check approval contract", approval_checks
    elif task_id.startswith("export-") and set(sources) == {"export.csv", "manifest.json"}:
        goal, observe = "Review export readiness", export_checks
    else:
        raise ValueError("No independent task contract")
    return adapter["Resume"](task_id, goal, ("no edits", "no execution"),
                             lambda files: observe(adapter["Check"], files))
