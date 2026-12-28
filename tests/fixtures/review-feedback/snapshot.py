"""Freeze public coverage for the private T20 handoff outside evaluation workspaces."""

import hashlib
import json
import runpy

from scripts.catalog import ROOT, digest, read_json
from scripts.export_catalog import public_catalog


def _inputs(root):
    validator = runpy.run_path(str(root / "scripts/validate-skills.py"))
    prep = validator["PREPARATION"]
    cases = root / "tests/scenarios/cases.json"
    expectations = cases.with_name("expectations.json")
    catalog = root / "bin/public-catalog.json"
    rows, sidecar, subjects = map(read_json, (cases, expectations, catalog))
    if subjects != public_catalog(root):
        raise ValueError("stale public catalog")
    validator["scenario_report"](root, rows, sidecar, subjects)
    paths = {cases, expectations, catalog}
    for name in {row["fixture"] for row in rows}:
        source = prep["fixture_source"](root, name)
        paths.update(p for p in source.rglob("*") if p.is_file()
                     and "__pycache__" not in p.parts and p.suffix != ".pyc")
    return dict(schema_version=1, case_ids=[c["id"] for c in rows],
                arms={c["id"]: list(prep["allowed_arms"](c)) for c in rows},
                files={p.relative_to(root).as_posix(): digest(p) for p in sorted(paths)})


def verify(folder, pin):
    """Read only the frozen copy. The trusted digest must come from outside it."""
    manifest = folder / "manifest.json"
    if folder.is_symlink() or manifest.is_symlink() or digest(manifest) != pin:
        raise ValueError("snapshot identity mismatch")
    record = read_json(manifest)
    actual = {}
    for path in folder.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError("invalid snapshot entry")
        if path.is_file() and path != manifest:
            actual[path.relative_to(folder).as_posix()] = digest(path)
    if actual != record["files"]:
        raise ValueError("snapshot file mismatch")
    return record


def freeze(folder):
    record = _inputs(ROOT)
    data = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    pin = hashlib.sha256(data).hexdigest()
    folder.mkdir(mode=0o700)
    for name in record["files"]:
        dest = folder / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT / name).read_bytes())
    (folder / "manifest.json").write_bytes(data)
    if verify(folder, pin) != _inputs(ROOT):
        raise ValueError("catalog or cases changed during capture")
    return pin
