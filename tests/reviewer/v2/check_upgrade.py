"""Rehearse T19 offline in a new directory. Requires Python 3.12, dev dependencies and Node.

Run with the v1.10.0 archive, frozen candidate archive and a NEW disposable
evidence directory. Keep the directory private. It contains complete backups.
"""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[3]
OLD = "0e0fbfdf555743733dc41237bc895607b9e77fea"
NEW = "ad282fa5b2f7a53b22cd086a74aaddea90db7754"
PINS = {
    OLD: ("1.10.0", "a8ee123d93931c552a63f3934ea9ed0279ffa085d3b8b355f31bbf109a69c9d6"),
    NEW: ("2.0.0", "010c68778e2c49539bcff5a2a74986b15157895fee7acf32233a030f6aa60eca"),
}
STATE = ".panda-suite-state.json"
JOURNAL = ".panda-suite-transaction"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(root):
    entries = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_symlink():
            value = ["link", os.readlink(p)]
        elif p.is_dir():
            value = ["dir"]
        else:
            assert p.is_file(), p
            value = ["file", digest(p.read_bytes())]
        entries[rel] = [p.lstat().st_mode, *value]
    return entries


def fingerprint(dest):
    return digest(json.dumps(snapshot(dest), sort_keys=True).encode()), digest((dest / STATE).read_bytes())


def backup(src, dst):
    shutil.copytree(src, dst, symlinks=True)
    assert snapshot(src) == snapshot(dst)
    return dst


def unpack(work, revision, archive):
    version, pin = PINS[revision]
    data = archive.read_bytes()
    if digest(data) != pin:
        raise ValueError(f"Unexpected {version} archive digest")
    source = subprocess.check_output(["git", "-C", str(ROOT), "archive", revision,
                                      "skills", "bin", "package.json", "LICENSE",
                                      "README.md", "README.th.md", "SOURCE_NOTICES.md", "scripts"])
    base = work / version
    with tarfile.open(fileobj=io.BytesIO(source)) as tree:
        tree.extractall(base / "source", filter="data")
    src = base / "source"
    files = {p.relative_to(src).as_posix() for p in src.rglob("*") if p.is_file()}
    files = {f for f in files if not f.startswith("scripts/")}
    for name, text in json.loads((src / "bin/packaged-files.json").read_text()).items():
        assert (src / name).read_bytes() == base64.b64decode(text)
        files.remove(name)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        assert sorted(tar.getnames()) == sorted("package/" + f for f in files)
        for item in tar:
            assert item.isfile() and tar.extractfile(item).read() == (src / item.name[8:]).read_bytes()
        tar.extractall(base, filter="data")
    assert json.loads((base / "package/package.json").read_text())["version"] == version
    print(version, revision, pin, len(files), "archive files verified")
    return base


def cli(base, dest, *args, hook=None, code=0, error=""):
    command = ["node"]
    if hook:
        command.extend(["--require", str(hook)])
    command.extend([str(base / "package/bin/panda-suite.js"), *args, "--destination", str(dest)])
    result = subprocess.run(command, cwd=dest.parent, stdin=subprocess.DEVNULL, timeout=45,
                            capture_output=True, text=True,
                            env=dict(PATH=os.environ["PATH"], HOME=str(base.parent / "home"),
                                     CI="1", PANDA_SUITE_SKIP_UPDATE_CHECK="1"))
    assert result.returncode == code and error in result.stderr, result
    if code == 0:
        assert result.stdout.splitlines()[-1] == f"Panda Suite {base.name}"
    print(dest.name, base.name, *args, "exit", result.returncode, result.stderr.strip())


def verify(base, dest):
    state = json.loads((dest / STATE).read_text())
    assert state["schemaVersion"] == 1 and state["packageVersion"] == base.name
    source = base / "source/skills"
    names = {p.name for p in source.iterdir()}
    assert len(names) == 29 and set(state["skills"]) == names
    assert {p.name for p in dest.iterdir()} == names | {STATE, "local-notes.txt"}
    assert (dest / "local-notes.txt").read_text() == "keep me"
    links = runpy.run_path(str(base / "source/scripts/validate-skills.py"))["local_links"]
    for name in names:
        folder = dest / name
        expected = {f: value[2] for f, value in snapshot(source / name).items() if value[1] == "file"}
        assert state["skills"][name]["files"] == expected
        actual = snapshot(folder)
        assert all(v[1] != "link" for v in actual.values())
        assert {f: v[2] for f, v in actual.items() if v[1] == "file"} == expected, name
        for doc in folder.rglob("*.md"):
            errors = links(doc, folder, standalone=True)
            assert not errors, errors
    print(dest.name, base.name, "29 trees, state and references verified", *fingerprint(dest))


def refusals(work, previous, candidate, same_version=False):
    for case in (("added",) if same_version else ("modified", "added", "deleted", "symlink")):
        label = "same-version-added" if same_version else case
        dest = backup(previous, work / label)
        entry = dest / "panda-write/SKILL.md"
        if case == "modified":
            entry.write_text(entry.read_text() + "\nLocal customization\n")
        elif case == "added":
            entry.with_name("local.md").write_text("local only")
        else:
            entry.unlink()
            if case == "symlink":
                entry.symlink_to("../local-notes.txt")
        saved = backup(dest, work / (label + "-backup"))
        before = fingerprint(saved)
        reason = "Symlink refused" if case == "symlink" else "Managed skill changed or missing"
        cli(candidate, dest, "update", code=1, error=reason)
        after = fingerprint(dest)
        assert before == after and snapshot(dest) == snapshot(saved)
        print(label, "before", *before, "after", *after)


def interrupt(work, previous, candidate):
    dest = backup(previous, work / "interrupted")
    # Stop a child after the first changed tree is in place, before state commit.
    hook = work / "stop.cjs"
    hook.write_text("""const fs = require('node:fs');
const rename = fs.renameSync;
fs.renameSync = function(from, to) {
  const result = rename.apply(this, arguments);
  if (from.endsWith('/staged/panda-brainstorm')) process.exit(73);
  return result;
};
""")
    cli(candidate, dest, "update", hook=hook, code=73)
    journal = dest / JOURNAL
    assert (dest / ".panda-suite-lock").is_dir()
    assert (journal / "state.before").read_bytes() == (previous / STATE).read_bytes() == (dest / STATE).read_bytes()
    assert json.loads((journal / "manifest.json").read_text())["command"] == "update"
    assert snapshot(journal / "backup/panda-brainstorm") == snapshot(previous / "panda-brainstorm")
    entry = "panda-brainstorm/SKILL.md"
    assert (dest / entry).read_bytes() == (candidate / "source/skills" / entry).read_bytes()
    assert (dest / entry).read_bytes() != (previous / entry).read_bytes()
    saved = snapshot(dest)
    cli(candidate, dest, "update", code=1, error="Interrupted transaction")
    assert snapshot(dest) == saved
    # The child has exited. Retain all interrupted bytes before restoring.
    dest.rename(work / "quarantined")
    backup(previous, dest)
    return dest


def main(old_tar, new_tar, work):
    if not __debug__:
        raise SystemExit("Assertions required")
    work.mkdir(mode=0o700)
    (work / "home").mkdir()
    prior = unpack(work, OLD, old_tar)
    candidate = unpack(work, NEW, new_tar)
    dest = work / "managed"
    cli(prior, dest, "install", "--all")
    (dest / "local-notes.txt").write_text("keep me")
    verify(prior, dest)
    original = fingerprint(dest)
    previous = backup(dest, work / "pre-upgrade")
    refusals(work, previous, candidate)
    cli(candidate, dest, "update")
    verify(candidate, dest)
    assert all(a != b for a, b in zip(original, fingerprint(dest)))
    refusals(work, dest, candidate, same_version=True)
    dest.rename(work / "upgraded")
    backup(previous, dest)
    verify(prior, dest)
    assert fingerprint(dest) == original
    interrupted = interrupt(work, previous, candidate)
    verify(prior, interrupted)
    assert fingerprint(interrupted) == original
    # A subsequent managed operation must accept the restored state.
    cli(prior, dest, "update")
    verify(prior, dest)
    assert fingerprint(dest) == original == fingerprint(previous)
    cli(candidate, interrupted, "update")
    verify(candidate, interrupted)
    assert snapshot(interrupted) == snapshot(work / "upgraded")
    print("Rollback and retry passed")


if __name__ == "__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
