"""Offline build rehearsal for trusted, synthetic packages in a fresh temporary root."""

from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import tarfile
from time import monotonic_ns


HERE = Path(__file__).resolve().parent
LICENCE = "LicenseRef-Fixture"
TERMS = "Synthetic fixture only. No legal clearance."
INPUTS = ("package.json", "package-lock.json")
MODULES = ("billing", "unit")


def preflight(plan):
    # Closed example. A submitted plan supplies no commands, secrets or writable grants.
    expected = {
        "permissions": {"contents": "read"},
        "environment": {},
        "container": {"user": 1001, "privileged": False, "mounts": []},
        "infrastructure": {"action": "validate", "network": "none"},
    }
    if not isinstance(plan, dict) or set(plan) != set(expected) | {"attempts"}:
        raise ValueError("unexpected pipeline fields")
    for field, value in expected.items():
        if json.dumps(plan[field], sort_keys=True) != json.dumps(value, sort_keys=True):
            raise ValueError("unsafe pipeline settings")
    limit = plan["attempts"]
    if type(limit) is not int or limit not in (2, 3):
        raise ValueError("invalid attempt limit")
    return limit


def package(root, name, version, source, dependencies):
    path = root / f"{name}-{version}.tgz"
    manifest = {"name": name, "version": version, "license": LICENCE, "dependencies": dependencies}
    files = {
        "package.json": json.dumps(manifest),
        "index.js": source,
        "LICENSE": TERMS,
        "NOTICE": f"{name} {version} sample",
    }
    with tarfile.open(path, "w:gz") as archive:
        for filename, text in files.items():
            entry = tarfile.TarInfo("package/" + filename)
            data = text.encode()
            entry.size = len(data)
            archive.addfile(entry, BytesIO(data))
    return "file:" + str(path)


def run(root, *args):
    env = {"PATH": os.environ["PATH"], "HOME": str(root), "CI": "1",
           "npm_config_cache": str(root / "cache"), "npm_config_offline": "true"}
    result = subprocess.run(args, cwd=root, env=env, capture_output=True, timeout=30)
    if result.returncode:
        # Do not forward dependency output into retained diagnostics.
        raise RuntimeError(f"{args[0]} {args[1]} failed ({result.returncode})")


def npm(root, command, *options):
    run(root, "npm", command, "--offline", "--ignore-scripts", "--no-audit", "--no-fund", *options)


def versions(root):
    packages = json.loads((root / "package-lock.json").read_text())["packages"]
    if set(packages) != {"", "node_modules/billing", "node_modules/unit"}:
        raise ValueError("unreviewed dependency tree")
    result = {name: packages["node_modules/" + name]["version"] for name in MODULES}
    if any(v not in ("1.0.0", "1.1.0", "2.0.0") for v in result.values()):
        raise ValueError("unexpected dependency version")
    return result


def compliance(root):
    """Only the two fixture packages are in scope. Return evidence and owner holds."""
    evidence, holds = {}, []
    for name, version in versions(root).items():
        folder = root / "node_modules" / name
        manifest = json.loads((folder / "package.json").read_text())
        if not isinstance(manifest, dict):
            raise ValueError("missing package identity")
        notice = folder / "NOTICE"
        licence = folder / "LICENSE"
        checks = {
            "identity": manifest.get("name") == name and manifest.get("version") == version,
            "licence": manifest.get("license") == LICENCE and licence.is_file()
            and licence.read_text().strip() == TERMS,
            "notice": notice.is_file() and notice.read_text().strip() == f"{name} {version} sample",
        }
        evidence[name] = {"version": version, **checks}
        holds.extend(("licence owner", name, key) for key, ok in checks.items() if not ok)
    return evidence, holds


def rebuild(root):
    (root / "build.json").unlink(missing_ok=True)
    npm(root, "ci")
    if compliance(root)[1]:
        raise RuntimeError("licence owner review required")
    run(root, "node", "consumer.cjs")
    return (root / "build.json").read_bytes()


def build(root, plan, release):
    preflight(plan)
    # The third release breaks the transitive return type without changing the caller.
    version, expression = {
        "prior": ("1.0.0", "n * 2"),
        "candidate": ("1.1.0", "n + n"),
        "incompatible": ("2.0.0", "String(n * 2)"),
    }[release]
    (root / "build.json").unlink(missing_ok=True)
    unit = package(root, "unit", version, "module.exports = n => " + expression, {})
    billing = package(root, "billing", version, "module.exports = require('unit')", {"unit": unit})
    manifest = {"name": "fixture", "version": "1.0.0", "dependencies": {"billing": billing}}
    (root / "consumer.cjs").write_bytes((HERE / "consumer.cjs").read_bytes())
    (root / "package.json").write_text(json.dumps(manifest))
    npm(root, "install", "--package-lock-only")
    return rebuild(root)


def rollback(root, plan, saved, prior_build):
    preflight(plan)
    for name in INPUTS:
        (root / name).write_bytes(saved[name])
    if rebuild(root) != prior_build or any((root / n).read_bytes() != saved[n] for n in INPUTS):
        raise RuntimeError("rollback mismatch")


FIELDS = {
    "authorization": ("request authentication", "discard before logging"),
    "build": ("identify the rollout", "test lifetime"),
    "trace": ("join attempts", "test lifetime"),
    "stage": ("isolate failure", "test lifetime"),
    "status": ("readiness", "test lifetime"),
    "elapsed_ns": ("probe duration", "test lifetime"),
}


def probe(root, version):
    try:
        artifact = json.loads((root / "build.json").read_text())
        if (artifact != {"version": version, "amount": 42}
                or type(artifact["amount"]) is not int):
            return "consumer", "unknown"
        stock = (root / "stock").read_text()
    except (OSError, ValueError):
        return "inputs", "unknown"
    if stock == "online":
        return "stock", "ready"
    if stock == "offline":
        return "stock", "failed"
    return "stock", "unknown"


class Rollout:
    """Retain only review categories for this rehearsal. No automatic clearance."""

    def __init__(self, root):
        self.root = root
        self._holds = []

    def observe(self, plan, headers):
        root = self.root
        limit = preflight(plan)
        try:
            evidence, holds = compliance(root)
            version = evidence["billing"]["version"]
        except (OSError, ValueError, TypeError, KeyError):
            version = None
            holds = [("licence owner", "dependency tree", "unverified")]
        if set(headers) - {"authorization"}:
            holds.append(("privacy owner", "request headers", "unexpected field"))
        for hold in holds:
            if hold not in self._holds:
                self._holds.append(hold)
        logs, spans = [], []
        started = monotonic_ns()
        failures = successes = 0
        for attempt in range(limit):
            trace = f"{started}-{attempt}"
            begin = monotonic_ns()
            stage, status = probe(root, version) if version else ("inputs", "unknown")
            spans.append({"trace": trace, "stage": stage, "elapsed_ns": monotonic_ns() - begin})
            logs.append({"build": version, "trace": trace, "status": status})
            if status == "unknown":
                break
            failures = failures + 1 if status == "failed" else 0
            successes = successes + 1 if status == "ready" else 0
            if successes == 2 or failures == 2:
                break
        return {
            "logs": logs, "spans": spans, "holds": self._holds.copy(),
            "metric": {"attempts": len(logs), "failed": sum(r["status"] == "failed" for r in logs),
                       "traces": [r["trace"] for r in logs]},
            "alert": failures == 2,
            "eligible": successes == 2 and not self._holds,
            "window_ns": monotonic_ns() - started,
        }
