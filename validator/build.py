"""Build an offline, relocatable validator from a standalone CPython distribution."""

import json
import platform
import shutil
import sys
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(home):
    target = (sys.platform, platform.machine())
    platforms = {("darwin", "arm64"): "darwin-arm64", ("linux", "x86_64"): "linux-x64"}
    base = Path(sys.base_prefix)
    if target not in platforms or sys.version_info[:2] != (3, 12) or not (base / "BUILD").exists():
        raise SystemExit("Build on target with standalone CPython 3.12")
    version = json.loads((ROOT / "package.json").read_text())["version"]
    folder = home / ".panda-suite" / "validators" / version / platforms[target]
    folder.mkdir(parents=True, exist_ok=False)

    def copy(src, dest):
        file = folder / dest
        file.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(src, file)

    copy(base / "bin/python3.12", "bin/python3.12")
    shutil.copytree(
        base / "lib",
        folder / "lib",
        ignore=shutil.ignore_patterns("site-packages", "__pycache__", "*.pyc", "*.a"),
    )
    versions = {}
    for line in (ROOT / "validator/runtime.txt").read_text().splitlines():
        name, pin = line.split("==")
        dist = distribution(name)
        if dist.version != pin:
            raise ValueError(name + " version mismatch")
        versions[name] = pin
        for f in dist.files:
            if ".." not in f.parts and not f.is_absolute() and f.suffix != ".pyc":
                copy(dist.locate_file(f), Path("deps") / f)
    for module in (
        "catalog",
        "checkpoint",
        "validate_plan_dag",
        "validate_worker",
        "check_budgets",
    ):
        rel = "scripts/" + module + ".py"
        copy(ROOT / rel, rel)
    for name in ("checkpoint", "worker", "plan"):
        rel = "tests/schemas/" + name + ".schema.json"
        copy(ROOT / rel, rel)
    copy(ROOT / "validator/run.py", "run.py")
    (folder / "runtime.json").write_text(
        json.dumps(
            dict(
                version=version,
                platform=platforms[target],
                python=platform.python_version(),
                dependencies=versions,
            )
        )
    )
    return folder


if __name__ == "__main__":
    print(build(Path(sys.argv[1]).resolve()))
