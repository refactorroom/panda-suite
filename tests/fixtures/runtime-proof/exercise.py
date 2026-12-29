"""Run the approved before/after sources in separate disposable directories."""

from difflib import unified_diff
import hashlib
import json
import os
import platform
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
APP = HERE.parent / "verify-app"
TARGET = Path(".agents/skills/verify-ledger")
SINGLE = ["--name", "Ada"]
DUPLICATE = SINGLE + ["--name", "Bea"]
INVALID = ["--name", "123"]
REQUEST = ["verify", "--allow"]
DENY = ["verify", "--deny"]
# Only these lines differ between the two revisions of each fixture.
EDITS = {
    "Bug Fix": ("ledger.py", '        trace(f"accept {key}={value}")',
                '        if key in values:\n            raise ValueError("duplicate --name")\n'
                '        trace(f"accept {key}={value}")'),
    "Refactoring": ("ledger.py", 'name = parse(sys.argv[1:])["--name"]', 'name = options["--name"]'),
    "Feature": ("request.py", 'trace("discovered cli.cjs")', 'trace("discovered cli.cjs")\ngenerate()'),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inventory(path):
    return {str(p.relative_to(path)): sha(p.read_bytes()) for p in sorted(path.rglob("*")) if p.is_file()}


def follow_guide(project, env):
    guide = (project / TARGET / "SKILL.md").read_text()
    raw_map = (project / TARGET / "references/feature-map.json").read_bytes()
    action, = re.findall(r"^    node (.+)$", guide, re.MULTILINE)
    command = action.split()
    if command != [str(TARGET / "run.cjs"), "--approved", sha(raw_map)]:
        raise AssertionError("unexpected generated command")
    result = subprocess.run(["node", *command], cwd=project, env=env, capture_output=True,
                            check=True, timeout=25)
    meta, record = map(json.loads, result.stdout.splitlines())
    folder = Path(meta["evidence"]).resolve()
    if folder.parent != project.parent or meta["revision"] != json.loads(raw_map)["revision"]:
        raise AssertionError("unexpected evidence path or revision")
    processes = record.pop("processes")
    for child in processes:
        if not child["exited"] or child["code"] != 0:
            raise AssertionError("unclean exit")
        try:
            os.kill(child["pid"], 0)
        except ProcessLookupError:
            continue
        raise AssertionError("owned CLI still running")
    return dict(record=record, exits=[child["code"] for child in processes],
                state=json.loads((folder / "add.json").read_bytes()), command=action)


def run(name, source, argv, scripts):
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        project = root / "project"
        project.mkdir()
        env = dict(PATH=os.environ["PATH"], HOME=str(root), TMPDIR=str(root), LC_ALL="C")
        if name == "request.py":
            shutil.copytree(APP, project, dirs_exist_ok=True)
            for script in ("bootstrap.cjs", "run.cjs"):
                shutil.copyfile(scripts / script, root / script)
        else:
            (project / "ledger").write_bytes(b"seed\n")
        environment = f"{platform.system()} {platform.machine()} Python {platform.python_version()} LC_ALL=C"
        if name == "request.py":
            environment += " Node " + subprocess.check_output(
                ["node", "--version"], env=env, cwd=root, text=True).strip()
        initial = inventory(root)
        fixture = sha(json.dumps(initial, sort_keys=True).encode())
        entry = root / name
        entry.write_bytes(source)
        cmd = [sys.executable, "-I", "-B", "../" + name, *argv]
        result = subprocess.run(cmd, cwd=project, env=env, capture_output=True, timeout=35)
        if entry.read_bytes() != source:
            raise AssertionError("changed fixture entry")
        trace = (project / "trace").read_text().splitlines()
        action = None
        if name == "request.py":
            state = "absent"
            if (project / TARGET).exists():
                if argv != REQUEST or result.returncode != 0:
                    raise AssertionError("unexpected verifier emission")
                state = "emitted"
                action = follow_guide(project, env)
            else:
                if (project / ".agents").exists():
                    raise AssertionError("unexpected project write")
            for path, digest in initial.items():
                if sha((root / path).read_bytes()) != digest:
                    raise AssertionError("changed input")
            allowed = set(initial) | {name, "project/trace"}
            if action:
                allowed.update(str(Path("project") / TARGET / p) for p in
                               ("run.cjs", "SKILL.md", "references/feature-map.json"))
                allowed.add(str(next(root.glob("verify-ledger-*/add.json")).relative_to(root)))
            if set(inventory(root)) != allowed:
                raise AssertionError("unexpected fixture effects")
        else:
            state = (project / "ledger").read_bytes().decode()
        actual = dict(exit=result.returncode, output=result.stdout.decode(), error=result.stderr.decode(),
                      state=state)
        return dict(input=json.dumps(cmd), actual=actual, fixture=fixture, environment=environment,
                    trace=trace, action=action)


def exercise(title, scripts):
    name, old, new = EDITS[title]
    before = (HERE / name).read_bytes()
    if before.count(old.encode()) != 1:
        raise AssertionError("ambiguous patch")
    cases, neighbor = {
        "Bug Fix": ([DUPLICATE], SINGLE),
        "Refactoring": ([SINGLE, INVALID], ["--name"]),
        "Feature": ([REQUEST], DENY),
    }[title]
    baseline = [run(name, before, args, scripts) for args in cases]
    after = before.replace(old.encode(), new.encode())
    patch = "".join(unified_diff(before.decode().splitlines(True), after.decode().splitlines(True),
                                 fromfile="a/" + name, tofile="b/" + name))
    replay = [run(name, after, args, scripts) for args in cases]
    regression = run(name, after, neighbor, scripts)
    return dict(site=name, before=sha(before), after=sha(after), baseline=baseline, patch=patch,
                replay=replay, regression=regression)


if __name__ == "__main__":
    scripts = HERE.parents[2] / "skills/panda-verify-bootstrap/scripts"
    print(json.dumps({title: exercise(title, scripts) for title in EDITS}, indent=2))
