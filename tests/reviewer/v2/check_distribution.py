"""Offline T18 inventory probe. Run on macOS with dev requirements and the frozen tgz.

python -B tests/reviewer/v2/check_distribution.py /absolute/path/panda-suite-2.0.0.tgz
Requires Git, Node, Codex and Claude Code. No task prompts or model runs.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[3]
REVISION = "ad282fa5b2f7a53b22cd086a74aaddea90db7754"
DIGEST = "010c68778e2c49539bcff5a2a74986b15157895fee7acf32233a030f6aa60eca"
CHANGED = {"panda-" + n for n in "lead skill-lab brainstorm debugger plan test review execute".split()}


def inventory(path):
    files = {}
    for item in path.rglob("*"):
        assert not item.is_symlink(), item
        if item.is_file():
            files[str(item.relative_to(path))] = hashlib.sha256(item.read_bytes()).hexdigest()
    return files


def claude(project, names, plugin=None):
    args = ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json",
            "--verbose", "--no-session-persistence", "--tools", ""]
    if plugin:
        args.extend(["--plugin-dir", str(plugin)])
    request = {"type": "control_request", "request_id": "inventory", "request": {"subtype": "initialize"}}
    output = subprocess.check_output(args, cwd=project, text=True, timeout=30,
                                     input=json.dumps(request) + "\n")
    response, = [m["response"] for m in map(json.loads, output.splitlines())
                 if m["type"] == "control_response" and m["response"]["request_id"] == "inventory"]
    assert response["subtype"] == "success", response["subtype"]
    commands = [c["name"] for c in response["response"]["commands"]]
    selectors = sorted(c for c in commands if c.split(":")[-1].startswith("panda-")
                       or c.split(":")[-1] == "buddhist-method")
    prefix = "panda-suite:" if plugin else ""
    assert selectors == sorted(prefix + n for n in names), selectors
    print("Claude", plugin or project, selectors)


def probe(work, archive):
    try:
        (work.parent / "write-control").touch(exist_ok=False)
    except PermissionError:
        print("Outside write denied")
    else:
        raise AssertionError("Write escaped the disposable home")
    source = work / "source"
    # Keep reviewer fixtures outside the plugin and standalone discovery roots.
    snapshot = subprocess.check_output(["git", "-C", str(ROOT), "archive", REVISION,
                                        "skills", "plugin.json", ".agents", ".claude-plugin", "scripts"])
    with tarfile.open(fileobj=io.BytesIO(snapshot)) as tree:
        tree.extractall(source, filter="data")
    with tarfile.open(fileobj=io.BytesIO(archive)) as package:
        assert len(package.getmembers()) == 178
        package.extractall(work, filter="data")
    validator = runpy.run_path(str(source / "scripts/validate-skills.py"))
    names = validator["EXPECTED"]
    assert len(names) == 29 and CHANGED <= names
    assert {p.name for p in (source / "skills").iterdir()} == names
    codex = runpy.run_path(str(ROOT / "tests/check_codex_discovery.py"))["check"]
    print(REVISION, DIGEST, subprocess.check_output(["claude", "--version"], text=True).strip())
    empty = work / "empty"
    empty.mkdir()
    claude(empty, set())
    claude(empty, names, source)
    for selection in [names, *({n} for n in sorted(CHANGED))]:
        project = work / ("all" if selection == names else next(iter(selection)))
        destination = project / ".claude/skills"
        subprocess.run(["git", "init", "-q", str(project)], check=True)
        options = ["--all"] if selection == names else ["--skill", project.name]
        subprocess.run(["node", str(work / "package/bin/panda-suite.js"), "install",
                        "--destination", str(destination), *options], cwd=project,
                       stdin=subprocess.DEVNULL, check=True, timeout=30)
        state = json.loads((destination / ".panda-suite-state.json").read_text())
        assert state["packageVersion"] == "2.0.0" and set(state["skills"]) == selection
        assert {p.name for p in destination.iterdir()} == selection | {".panda-suite-state.json"}
        for name in sorted(selection):
            folder = destination / name
            hashes = inventory(folder)
            assert hashes == inventory(source / "skills" / name) == state["skills"][name]["files"]
            for doc in folder.rglob("*.md"):
                errors = validator["local_links"](doc, folder, standalone=True)
                assert not errors, errors
        claude(project, selection)
        codex(source, selection, isolated=True)
    # Negative control in the disposable solo install, after all host checks.
    plan = work / "panda-plan/.claude/skills/panda-plan"
    (plan / "references/dependencies.md").unlink()
    errors = validator["local_links"](plan / "SKILL.md", plan, standalone=True)
    assert any("missing reference: references/dependencies.md" in error for error in errors), errors
    print("Missing reference detected. Inventory only. Host behavior remains unverified.")


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    archive = Path(sys.argv[1]).read_bytes()
    if hashlib.sha256(archive).hexdigest() != DIGEST:
        raise SystemExit("Unexpected T17 archive digest")
    with tempfile.TemporaryDirectory(prefix="panda-t18-") as tmp:
        home = Path(tmp).resolve() / "home"
        home.mkdir()
        manifests = ("plugin.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json")
        if any((p / manifest).exists() for p in home.parents for manifest in manifests):
            raise SystemExit("Choose TMPDIR outside plugin trees")
        for name in ("tmp", ".claude", ".codex"):
            (home / name).mkdir()
        env = dict(PATH=os.environ["PATH"], HOME=str(home), TMPDIR=str(home / "tmp"),
                   CODEX_HOME=str(home / ".codex"), CLAUDE_CONFIG_DIR=str(home / ".claude"),
                   CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_AUTOUPDATER="1", LANG="en_US.UTF-8")
        profile = ('(version 1)(allow default)(deny network*)(deny file-write*)'
                   '(deny file-read* (subpath (param "AGENTS")) (subpath (param "CLAUDE"))'
                   ' (subpath (param "CODEX")))'
                   '(allow file-write* (subpath (param "WORK")) (literal "/dev/null") (literal "/dev/tty"))')
        subprocess.run(["/usr/bin/sandbox-exec", "-D", f"WORK={home}",
                        "-D", f"AGENTS={Path.home() / '.agents/skills'}",
                        "-D", f"CLAUDE={Path.home() / '.claude/skills'}",
                        "-D", f"CODEX={Path.home() / '.codex/skills'}", "-p", profile,
                        sys.executable, "-B", "-c",
                        "import runpy,sys,pathlib; runpy.run_path(sys.argv[1])['probe']"
                        "(pathlib.Path.cwd(),sys.stdin.buffer.read())", str(Path(__file__).resolve())],
                       input=archive, cwd=home, env=env, check=True, timeout=240)


if __name__ == "__main__":
    main()
