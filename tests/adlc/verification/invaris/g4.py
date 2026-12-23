"""Run from a trusted checkout with python -I -B g4.py INVARIS NEW_DIRECTORY.

Use a qualified absolute CLI path. Only the disposable trace and harness are
copied by Invaris. Keep this launcher, reviewer and reports outside that tree.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

from reviewer.adlc.verification import approval_guard
from test_adlc_transitions import journey


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(root, python, reviewer):
    work = root / "work"
    work.mkdir()
    (root / "tmp").mkdir()
    harness = json.loads((HERE / "approval.json.tmpl").read_text())
    guard = harness["guards"][0]
    guard["program"] = str(python)
    guard["args"][-1] = str(reviewer)
    (work / "invaris.json").write_text(json.dumps(harness, indent=2) + "\n")
    (work / "trace.json").write_text(json.dumps(journey(), indent=2) + "\n")
    return digest((work / "invaris.json").read_bytes())


def verify(root, target, harness_digest):
    """Require current V04 inputs, native decisions, exact findings and cleanup."""
    work = root / "work"
    raw = (work / "invaris.json").read_bytes()
    trace = (work / "trace.json").read_bytes()
    if digest(raw) != harness_digest:
        raise ValueError("changed harness")
    config = json.loads(raw)
    if trace != (json.dumps(journey(), indent=2) + "\n").encode():
        raise ValueError("changed trace")
    if any((root / "tmp").iterdir()) or sorted(p.name for p in work.iterdir()) != ["invaris.json", "trace.json"]:
        raise ValueError("unexpected workspace residue")
    for action in ("check", "challenge"):
        report = json.loads((root / (action + ".json")).read_bytes())
        if (report["schemaVersion"] != "invaris.evidence/v1alpha2"
                or report["configDigest"] != "sha256:" + digest(raw)
                or report["action"] != action or report["target"] != str(target)
                or report["decision"] != "ACCEPT" or report["gate"]["allowWeakEvidence"]
                or (root / (action + ".exit")).read_text().strip() != "0"):
            raise ValueError("unverified " + action)
        if action == "check":
            check, = report["checks"]
            if (report["gate"]["requiredGuards"] != ["n2"] or report["targetCount"] != 1
                    or check["id"] != "n2" or check["policyId"] != approval_guard.POLICY
                    or check["status"] != "PASS" or check["inspected"] != 1
                    or check["findings"] or check["exitCode"] != 0):
                raise ValueError("invalid baseline")
            continue
        ids = list(approval_guard.RULES)
        if (report["targetCount"] != len(ids) or [p["id"] for p in report["proofs"]] != ids
                or report["gate"]["requiredProofs"] != ids):
            raise ValueError("missing or unexpected proofs")
        for spec, proof in zip(config["challenges"], report["proofs"], strict=True):
            before, after = spec["before"].encode(), spec["after"].encode()
            mutation = dict(path="trace.json", beforeSha256=digest(trace),
                            afterSha256=digest(trace.replace(before, after)))
            if (trace.count(before) != 1 or proof["mutation"] != mutation
                    or not approval_guard.matches(proof, spec["id"])):
                raise ValueError("unverified " + spec["id"])


def run(binary, root):
    root.mkdir()
    work = root / "work"
    pin = prepare(root, sys.executable, Path(approval_guard.__file__).resolve())
    env = dict(PATH=os.defpath, TMPDIR=str(root / "tmp"), HOME=str(root))
    for action in ("check", "challenge"):
        proc = subprocess.run([binary, action, "invaris.json"], cwd=work, env=env,
                              capture_output=True, timeout=90)
        (root / (action + ".json")).write_bytes(proc.stdout)
        (root / (action + ".stderr")).write_bytes(proc.stderr)
        (root / (action + ".exit")).write_text(str(proc.returncode))
        proc.check_returncode()
    verify(root, work, pin)


if __name__ == "__main__":
    exe, output = map(Path, sys.argv[1:])
    if not exe.is_absolute():
        raise SystemExit("expected absolute Invaris path")
    run(exe, output.resolve())
