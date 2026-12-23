"""Offline VI-1 preparation. No performer, import, evaluation or comparison."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
TESTS = HERE.parents[2]
REVISIONS = {"r1": "ec274fb65f1b98dd01975ff489ff549bf5ceec75",
             "r2": "28854e4b8b43f40e6c085bf562e7548b20b28843"}
SKILLS = ("lead", "craft", "debugger", "test", "execute", "review", "plan")
BINARY = "d2dd171f93314f1531e909959efcea233a812dc1082931a69c9d5c06080d5b5e"


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def save(path, value):
    write(path, (json.dumps(value, indent=2) + "\n").encode())


def bundle(revision, skill):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=TESTS.parent)

    root = "skills/panda-" + skill
    paths = [root + "/SKILL.md"]
    refs = git("ls-tree", "-r", "--name-only", revision, root + "/references").decode()
    paths.extend(p for p in refs.splitlines() if p.endswith(".md"))
    return b"\n".join(b"# " + p.encode() + b"\n" + git("show", revision + ":" + p)
                      for p in paths)


def materialize(root, revision, pilot):
    instructions = []
    for skill in SKILLS:
        path = "instructions/" + skill + ".txt"
        write(root / path, bundle(revision, skill))
        instructions.append(dict(path=path, revision=revision))
    cases = []
    for key, item in pilot.items():
        fixture, task, oracle = "fixtures/" + key, "tasks/" + key + ".txt", "reviewer/" + key + ".json"
        write(root / task, (item["task"] + "\n").encode())
        protected = []
        criteria = []
        for name, content in item["fixture"].items():
            write(root / fixture / name, content.encode())
            if name not in item["allowed"]:
                protected.append(name)
                criteria.append(dict(id="keep-" + name.split(".")[0], kind="unchanged",
                                     required=True, path=name))
        for name in item["allowed"]:
            criteria.append(dict(id="has-" + name.split(".")[0].replace("_", "-"),
                                 kind="exists", required=True, path=name))
        save(root / oracle, dict(schemaVersion="evaris.oracle/v1alpha1", criteria=criteria))
        source = digest(json.dumps(item["fixture"], sort_keys=True).encode())
        cases.append(dict(id=key, fixture=fixture, task=task, oracle=oracle, sourceRevision=source,
                          allowedChanges=item["allowed"], protectedPaths=protected, requiresReview=True))
    save(root / "reviewer/pilot.json", pilot)
    save(root / "experiment.json", dict(
        schemaVersion="evaris.experiment/v1alpha1", id="adlc-vi1-v06", mode="comparison",
        revision=revision, cases=cases, reviewerFiles=["reviewer/pilot.json"],
        arms=[dict(id="baseline", instructions=[]), dict(id="specialist", instructions=instructions)],
        outputRoot="evidence", constraints=dict(tools="offline shell and editor",
                                               permissions="one assigned workspace",
                                               budget="matched ceiling required before launch")))


def inventory(root):
    return {str(p.relative_to(root)): digest(p.read_bytes()) for p in sorted(root.rglob("*"))
            if p.is_file()}


def prepare(root, binary):
    if digest(binary.read_bytes()) != "sha256:" + BINARY:
        raise ValueError("expected the qualified V01 Darwin ARM64 Evaris binary")
    root.mkdir(mode=0o700)
    pilot = json.loads((HERE / "pilot.json").read_bytes())
    for side, revision in REVISIONS.items():
        materialize(root / side, revision, pilot)
    # Seal both sides before the first preparation. Refuse any input drift.
    pins = inventory(root)
    save(root / "freeze.json", dict(files=pins, binary=str(binary), sha256=BINARY,
                                   origin="external-agent", grader="builtin/1", verification=None))
    for action in ("validate", "prepare"):
        for side in REVISIONS:
            if any(digest((root / p).read_bytes()) != value for p, value in pins.items()):
                raise ValueError("input drift")
            base = root / side
            args = [str(binary), action, "--experiment", str(base / "experiment.json")]
            if action == "prepare":
                args.extend(["--tasks-root", str(base / "workspaces")])
            proc = subprocess.run(args, cwd=base, env={"PATH": os.defpath, "HOME": str(base)},
                                  capture_output=True, timeout=60)
            write(base / (action + ".out"), proc.stdout)
            write(base / (action + ".err"), proc.stderr)
            save(base / (action + ".json"), dict(argv=args, exit=proc.returncode))
            proc.check_returncode()


if __name__ == "__main__":
    os.umask(0o077)
    prepare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(strict=True))
