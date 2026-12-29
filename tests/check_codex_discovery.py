"""Optional real Codex discovery check. Requires the installed Codex CLI; no model run."""

import json
import queue
import runpy
import subprocess
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(root=ROOT, selected=None, isolated=False):
    if not __debug__:
        raise SystemExit("Assertions required")
    root = root.resolve()
    install = runpy.run_path(str(root / "scripts/install-skills.py"))["install"]
    expected = sorted(p.name for p in (root / "skills").iterdir() if p.is_dir())
    with (
        tempfile.TemporaryDirectory(prefix="panda-codex-discovery-") as temp,
        tempfile.TemporaryFile() as errors,
    ):
        repo = Path(temp).resolve()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        names = expected if selected is None else sorted(selected)
        dest = repo / ".agents/skills"
        install(root, dest, names)
        if isolated:

            def files(folder):
                return {
                    p.relative_to(folder): p.read_bytes()
                    for p in folder.rglob("*")
                    if p.is_file()
                }

            assert sorted(p.name for p in dest.iterdir()) == names
            for name in names:
                assert files(dest / name) == files(root / "skills" / name), name
        process = subprocess.Popen(
            ["codex", "app-server", "--stdio"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=errors,
            text=True,
        )
        messages = queue.Queue()

        def read():
            for line in process.stdout:
                try:
                    messages.put(json.loads(line))
                except json.JSONDecodeError:
                    continue

        threading.Thread(target=read, daemon=True).start()
        request_id = 0

        def rpc(method, params):
            nonlocal request_id
            request_id += 1
            process.stdin.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": request_id,
                        "method": method,
                        "params": params,
                    }
                )
                + "\n"
            )
            process.stdin.flush()
            while True:
                response = messages.get(timeout=20)
                if response.get("id") == request_id:
                    if "error" in response:
                        raise RuntimeError(response["error"]["message"])
                    return response["result"]

        try:
            rpc(
                "initialize",
                {
                    "clientInfo": {
                        "name": "panda_suite_validation",
                        "version": "0.1.0",
                    },
                    "capabilities": {"experimentalApi": True},
                },
            )
            process.stdin.write('{"jsonrpc":"2.0","method":"initialized"}\n')
            process.stdin.flush()
            plugin = rpc(
                "plugin/read",
                {
                    "pluginName": "panda-suite",
                    "marketplacePath": str(root / ".agents/plugins/marketplace.json"),
                },
            )["plugin"]
            plugin_names = sorted(s["name"] for s in plugin["skills"])
            assert plugin_names == ["panda-suite:" + n for n in expected], plugin_names
            for skill in plugin["skills"]:
                name = skill["name"].split(":")[-1]
                assert (
                    Path(skill["path"]).resolve() == root / "skills" / name / "SKILL.md"
                ), skill["path"]
                assert skill["enabled"], name
            direct = rpc("skills/list", {"cwds": [str(repo)], "forceReload": True})
            local = []
            origins = {}
            protected = sorted(
                name
                for name, row in json.loads(
                    (root / "bin/public-catalog.json").read_text()
                ).items()
                if row["mode"] == "user-only" and name in names
            )
            for entry in direct["data"]:
                for skill in entry["skills"]:
                    path = Path(skill["path"]).resolve()
                    name = skill["name"]
                    if name in expected:
                        origins.setdefault(name, set()).add(path)
                    if path.is_relative_to(repo):
                        assert (
                            name in names
                            and path == repo / ".agents/skills" / name / "SKILL.md"
                        ), (name, path)
                        assert skill["enabled"], name
                        local.append(name)
                    elif isolated and (
                        name.split(":")[-1] in expected or name.startswith("panda-")
                    ):
                        raise AssertionError(
                            f"Unexpected external skill {name} at {path}"
                        )
                assert not entry["errors"], entry["errors"]
            assert names == sorted(local), (names, local)
            print(
                json.dumps(
                    {
                        "codex": subprocess.check_output(
                            ["codex", "--version"], text=True
                        ).strip(),
                        "portable_plugin_skills": expected,
                        "plugin_selectors": plugin_names,
                        "plugin_root": str(root),
                        "standalone_root": str(repo / ".agents/skills"),
                        "standalone_repo_skills": sorted(local),
                        "duplicate_selectors": sorted(
                            n for n, paths in origins.items() if len(paths) > 1
                        ),
                        "explicit_only_listed": protected,
                        "default_context": "unverified",
                        "primary_selection": "unverified",
                        "installed": plugin["summary"]["installed"],
                        "note": "Read-only discovery; no installation, model invocation, or global configuration change.",
                    },
                    indent=2,
                )
            )
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    check()
