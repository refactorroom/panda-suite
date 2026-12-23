"""Verify a pristine V06 pair before dispatch. Never grade a performer."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from prepare import BINARY, HERE, REVISIONS, TESTS, digest, inventory, materialize

CASES = ("q-01", "ac-08", "control-1", "control-2")


def require(condition, label):
    if not condition:
        raise ValueError(label)


def read(path):
    return json.loads(path.read_bytes())


def verify(root):
    pins = read(root / "freeze.json")
    require(pins["sha256"] == BINARY and digest(Path(pins["binary"]).read_bytes()) ==
            "sha256:" + BINARY, "binary changed")
    require((pins["origin"], pins["grader"], pins["verification"]) ==
            ("external-agent", "builtin/1", None), "comparison contract")
    pilot = read(HERE / "pilot.json")
    catalog = {row["id"]: row for row in read(TESTS / "adlc-cases.json")}
    catalog.update(read(TESTS / "adlc/qualification.json")["probes"])
    require(tuple(pilot) == CASES, "case selection")
    for key, item in pilot.items():
        require(item["source"] == key.upper() and item["expected"] == catalog[key.upper()]["expected"],
                "catalogue drift " + key)
        allowed = ["rounding.py", "test_rounding.py"] if key == "q-01" else []
        require(item["allowed"] == allowed and item["forbidden"].strip(), "scope " + key)
    with TemporaryDirectory() as tmp:
        for side, revision in REVISIONS.items():
            materialize(Path(tmp) / side, revision, pilot)
        require(inventory(Path(tmp)) == pins["files"], "frozen design changed")

    rows, identities, inodes, paired = [], set(), set(), {}
    for side in REVISIONS:
        base = root / side
        store = base / "evidence"
        prep = read(base / "prepare.out")
        identity = prep["id"]
        require(identity and identity not in identities, "preparation identity")
        identities.add(identity)
        config = read(base / "experiment.json")
        sha = digest((base / "experiment.json").read_bytes())
        frozen = store / "inputs" / sha.split(":")[1]
        committed = store / "preparations" / identity
        require(read(base / "validate.out") == dict(valid=True, experimentId=config["id"],
                                                     configDigest=sha), "validation")
        require(prep["configDigest"] == sha and prep["experimentId"] == config["id"]
                and read(committed / "preparation.json") == prep
                and read(store / "experiment.json") == config, "store binding")
        require(all((p / "COMMITTED").is_file() for p in (store, committed, frozen))
                and list(committed.parent.iterdir()) == [committed], "incomplete preparation")
        for folder in ("runs", "evaluations", "reports", "comparisons"):
            require(not any((store / folder).glob("*")), "store already used")
        for name, pin in pins["files"].items():
            if name.startswith(side + "/"):
                require(digest((root / name).read_bytes()) == pin, name)
                if not name.endswith("/reviewer/pilot.json"):
                    require(digest((frozen / Path(name).relative_to(side)).read_bytes()) == pin, name)
        reviewer, = prep["reviewerFiles"]
        require(Path(reviewer["path"]) == base / "reviewer/pilot.json" and
                reviewer["sha256"] == pins["files"][side + "/reviewer/pilot.json"], "rubric")
        work = base / "workspaces"
        require(Path(prep["tasksRoot"]) == work and not any(p.is_symlink() for p in work.rglob("*")),
                "workspace identity or link")
        remaining = {(key, arm) for key in CASES for arm in ("baseline", "specialist")}
        declared = set()
        for t in prep["tasks"]:
            key, arm = t["caseId"], t["armId"]
            remaining.remove((key, arm))
            require(t["workspace"] == f"{identity}/{key}/{arm}", "workspace path")
            tree = work / t["workspace"]
            item = pilot[key]
            files = {name: digest(data.encode()) for name, data in item["fixture"].items()}
            require({x["path"]: x["sha256"] for x in t["initialFiles"]} == files, "fixture")
            refs = config["arms"][int(arm == "specialist")]["instructions"]
            expected = [r | dict(sha256=pins["files"][side + "/" + r["path"]]) for r in refs]
            require(t["instructions"] == expected, "instruction treatment")
            task = item["task"] + "\n"
            require(t["taskDigest"] == digest(task.encode()) and
                    t["oracleDigest"] == pins["files"][f"{side}/reviewer/{key}.json"], "task/oracle")
            generated = {}
            for i, ref in enumerate(expected):
                path = f".evaris-instructions/{i:03d}.txt"
                generated[path] = ref["sha256"]
                task += f"\nRead instruction: {path}\n"
            generated["TASK.txt"] = digest(task.encode())
            require({x["path"]: x["sha256"] for x in t["generatedFiles"]} == generated
                    and generated["TASK.txt"] == t["promptDigest"], "generated files")
            require(inventory(tree) == files | generated, "workspace content " + str(tree))
            for path in files | generated:
                file = tree / path
                stat = file.stat()
                require(stat.st_nlink == 1 and stat.st_ino not in inodes and not stat.st_mode & 0o111,
                        "shared or executable input")
                inodes.add(stat.st_ino)
                declared.add(file)
            common = (t["taskDigest"], t["fixtureDigest"], t["oracleDigest"])
            require(paired.setdefault(key, common) == common, "unmatched inputs")
            rows.append(dict(side=side, preparation=identity, task=t, observed=None,
                             hostEvents=None, run=None, comparison=None))
        require(not remaining and declared == {p for p in work.rglob("*") if p.is_file()},
                "incomplete or extra tasks")
    return rows


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]).resolve()), indent=2))
