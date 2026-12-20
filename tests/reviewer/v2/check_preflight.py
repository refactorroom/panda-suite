"""Offline consistency check for the restricted T18 canary record. No launch or grading."""
import io
import json
from pathlib import Path
import re
import sys
import tarfile

from check_upgrade import NEW, OLD, PINS, digest

PARENT = "302509c9dd191d7d33868af9edb918996a212c2f73b5466eba1b890f365a27c5"
RECORD = "0ed4102a4bfd1b1ccbbdaea6830b981f9af525ec64426b5d9aff82dcb9a2ad8d"
RESOURCES = {"SKILL.md", "assets", "references", "scripts", "schemas"}


def inventory(path, commit):
    data = path.read_bytes()
    if digest(data) != PINS[commit][1]:
        raise ValueError("Unexpected release archive")
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        return {m.name[8:]: tar.extractfile(m).read() for m in tar
                if m.name.startswith("package/skills/") and m.name.split("/")[3] in RESOURCES}


def check_actions(profile, result, objects):
    # The broker records the hash of the JSON-encoded result of each action.
    expected = []
    inputs = {}
    for name, sha in sorted(profile["inputs"].items()):
        data = (objects / sha).read_bytes()
        assert digest(data) == sha
        inputs[name] = data
        expected.append(("read", name, data.decode()))
    for name in profile["writes"]:
        if name == "test_added.py":
            data = (b"import unittest\nclass Canary(unittest.TestCase):\n"
                    b"    def test_slot(self): self.assertTrue(True)\n")
        else:
            data = inputs[name] + b"\n# D3 canary\n"
        expected.append(("write", name, digest(data)))
    if inputs:
        execution, = result["executions"]
        assert execution["exit"] == 0 and execution["log"].strip().endswith("OK")
        assert re.search(r"Ran [1-9]\d* tests? in ", execution["log"])
        expected.append(("suite", None, execution))
    else:
        assert result["executions"] == []
    assert result["nativeForwarded"] == 0 and result["calls"] == len(expected)
    assert result["turns"] == (2 if inputs else 1)
    assert result["actions"] == [[op, name, digest(json.dumps(value).encode())]
                                 for op, name, value in expected]


def reconcile(rows, lock, catalogs, objects):
    profiles = lock["profiles"]
    selected = {(a["catalog"], a["selected"]) for a in lock["attempts"] if a["selected"]}
    expected = {("body", *item) for item in selected}
    expected.update(("layout", arm, p) for arm in catalogs for p in profiles)
    expected.update(("relay", p) for p in profiles)
    expected.update(("deny", n) for n in ("tokens", "turns", "textCalls", "deadline", "fixtureCalls"))
    threads = set()
    for kind, *args, result in rows:
        key = (kind, result["rejected"]) if kind == "deny" else (kind, *args)
        if key not in expected:
            raise ValueError(f"Duplicate or unexpected observation {key}")
        expected.remove(key)
        if kind == "deny":
            continue
        if kind == "relay":
            label, = args
            profile = profiles[label]
            check_actions(profile, result, objects)
            receipt = result["receipt"]
            if label.startswith("EXEC-1@"):
                assert receipt["receipt"] == "RECEIVED_ONLY"
                assert re.fullmatch("[a-f0-9]{64}", receipt["threadHash"])
                threads.add(receipt["threadHash"])
            else:
                assert receipt is None
            continue
        arm, selector = args
        files = catalogs[arm]
        names = sorted(p.split("/")[1] for p in files if p.endswith("/SKILL.md"))
        assert result["catalog"] == names
        assert result["nativeAdvertised"] == ["message_user", "view_image"]
        assert 0 < result["syntheticUnits"] <= 64000
        profile = profiles["text" if kind == "body" else selector]
        assert result["fixtureFiles"] == sorted(profile["inputs"])
        body = files[f"skills/{selector}/SKILL.md"] if kind == "body" else None
        assert result["selectedBody"] == (digest(body.decode().strip().encode()) if body else None)
    if expected or len(threads) != 2:
        raise ValueError("Missing observations or reused reviewer channel")


def main(root):
    if not __debug__:
        raise SystemExit("Assertions required")
    parent = (root / "v2-d3/launch-001/launch.json").read_bytes()
    if digest(parent) != PARENT:
        raise ValueError("Unexpected profile definition")
    lock = json.loads(parent)
    evidence = root / "v2-qualification"
    catalogs = {"ordinary": {}, "v1": inventory(root / "v2-t19/panda-suite-1.10.0.tgz", OLD),
                "v2": inventory(root / "v2-t17/panda-suite-2.0.0.tgz", NEW)}
    candidate = json.loads((evidence / "candidate-paths.json").read_bytes())
    for arm, expected in [("v1", lock["inventories"]["v1"]), ("v2", candidate)]:
        assert {k: digest(v) for k, v in catalogs[arm].items()} == expected
    raw = (evidence / "canary.jsonl").read_bytes()
    if digest(raw) != RECORD:
        raise ValueError("Unexpected canary record")
    rows = raw.splitlines()
    reconcile(map(json.loads, rows), lock, catalogs, root / "v2-d3/launch-001/objects")
    print(f"{len(rows)} synthetic records consistent. No model behavior or launch approval established.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
