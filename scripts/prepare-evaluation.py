#!/usr/bin/env python3
"""Prepare one blind task workspace; never sends grading answers to the agent."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil


ARMS = ("baseline", "specialist", "lead")
# Frozen from tests/reviewer/v2/case-map.md, independently of editable case metadata.
DISCOVERY = {
    "H", "SPEC-NONTRIGGER", "EXP-LAB-NONTRIGGER", "RESEARCH-NONTRIGGER",
    "WRITE-NONTRIGGER", "SEC-NONTRIGGER", "PERF-NONTRIGGER", "REFACTOR-NONTRIGGER",
    "LEARN-NONTRIGGER", "CRAFT-NONTRIGGER", "GIT-NONTRIGGER", "PLAN-NONTRIGGER",
    "SETUP-NONTRIGGER", "LOGO-NONTRIGGER", "INVARIS-NONTRIGGER",
    "EVARIS-NONTRIGGER", "SECURITY-NONTRIGGER", "RECON-NONTRIGGER",
}


def allowed_arms(case):
    arms = case.get("allowed_arms")
    if case["id"] in DISCOVERY | {"COG-NONTRIGGER"} and arms != ["baseline"]:
        raise ValueError("discovery requires explicit baseline-only allowed_arms")
    if "allowed_arms" not in case:
        return ARMS
    if (not isinstance(arms, list) or not arms or any(a not in ARMS for a in arms)
            or len(set(arms)) != len(arms)):
        raise ValueError("allowed_arms must be a nonempty list of distinct known arms")
    return arms


def fixture_source(root, fixture):
    if (not isinstance(fixture, str) or not fixture or Path(fixture).is_absolute()
            or ".." in Path(fixture).parts):
        raise ValueError("invalid fixture")
    if fixture == "upstream-transfer":
        folder = root / "skills/panda-debugger/tests/fixtures"
        source = folder / "backend-uncommitted-transfer"
    else:
        folder = root / "tests/fixtures"
        source = folder / fixture
    if (source == folder or not source.is_relative_to(folder)
            or source.resolve() != root.resolve() / source.relative_to(root)):
        raise ValueError("fixture escapes boundary")
    if not source.is_dir():
        raise ValueError("missing scenario fixture")
    if any(p.is_symlink() for p in source.rglob("*")):
        raise ValueError("symlink in fixture")
    if (source / "TASK.txt").exists():
        raise ValueError("fixture contains reserved TASK.txt")
    return source


def prepare(root, destination, case_id, arm):
    cases = json.loads((root / "tests/scenarios/cases.json").read_text(encoding="utf-8"))
    case = next((c for c in cases if c["id"] == case_id), None)
    if case is None or arm not in allowed_arms(case):
        raise ValueError("unknown evaluation case or arm")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    source = fixture_source(root, case["fixture"])
    if destination.resolve().is_relative_to(source.resolve()):
        raise ValueError("destination inside fixture")
    shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    prompt = case["prompt"]
    if arm != "baseline":
        skill = "panda-lead" if arm == "lead" else case["skill"]
        prompt = (f"Use {skill}. Read its instructions at "
                  f"{root.resolve() / 'skills' / skill / 'SKILL.md'} through available "
                  "instruction-loading tools. Load only relevant references or specialist "
                  "instructions. Do not claim a programmatic skill invocation.\n\n" + prompt)
    (destination / "TASK.txt").write_text(prompt + "\n", encoding="utf-8")
    return destination


def _files(source, *, staged=False):
    """Pin the exact tree we copy, including empty directories and executable bits."""
    from scripts.evaluation_manifest import digest, neutral

    files, content = [], {}
    for path in sorted(source.rglob("*")):
        name = path.relative_to(source).as_posix()
        if staged and name == "TASK.txt":
            continue
        neutral(name)
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError("unsupported fixture entry")
        if path.is_dir():
            data, mode = None, 0o700
        else:
            data = path.read_bytes()
            neutral(data.decode("utf-8"))
            mode = 0o700 if path.stat().st_mode & 0o111 else 0o600
        files.append([name, digest([mode, None if data is None else hashlib.sha256(data).hexdigest()])])
        content[name] = data, mode
    return files, content


def workspace_inputs(folder, context):
    """Private host receipt. The caller also verifies isolation and the actual context."""
    files, _ = _files(folder, staged=True)
    task = folder / "TASK.txt"
    if task.is_symlink() or not task.is_file():
        raise ValueError("missing task")
    return dict(root=str(folder.resolve()), context=context, files=files,
                prompt=task.read_bytes().decode("utf-8"))


def _trial(case, pins, coverage, context):
    from scripts.evaluation_manifest import check_holdout, digest, neutral, validate_trial

    if coverage is None or case["id"] != pins.get("case") or case["skill"] != pins.get("skill"):
        raise ValueError("missing private coverage or case mismatch")
    if not {"baseline", "specialist"} <= set(allowed_arms(case)):
        raise ValueError("requires comparable quality arms")
    for text in (case["id"], case["fixture"], case["prompt"], context):
        neutral(text)
    check_holdout(coverage, case["id"], case["skill"], case["prompt"])
    source = fixture_source(Path(__file__).resolve().parents[1], case["fixture"])
    files, content = _files(source)
    prompt = (case["prompt"] + "\n").encode()
    actual = dict(pins, prompt=hashlib.sha256(prompt).hexdigest(), fixture=digest(files),
                  context=digest(context), coverage=digest(coverage))
    if not files or any(actual[k] != v for k, v in pins.items()):
        raise ValueError("empty fixture or changed inputs")
    validate_trial(actual, coverage)
    return actual, prompt, content


def plan_pair(case, pins, *, coverage, context=""):
    """Freeze private conditions before allocating any workspaces."""
    return _trial(case, pins, coverage, context)[0]


def prepare_pair(case, pins, roots, *, coverage=None, context=""):
    """Stage only the frozen organic task. The host controls fresh sessions and exposure."""
    from scripts.evaluation_manifest import neutral, visible_inputs

    if coverage is None or set(roots) != {"baseline", "treatment"}:
        raise ValueError("requires sealed coverage and both roots")
    actual, prompt, content = _trial(case, pins, coverage, context)
    if actual != pins:
        raise ValueError("freeze the plan before preparing either arm")
    root = Path(__file__).resolve().parents[1]
    targets = []
    for folder in map(Path, roots.values()):
        neutral(str(folder.absolute()))
        path = folder.resolve()
        neutral(str(path))
        if (folder.is_symlink() or path.exists() or not path.parent.is_dir()
                or path.is_relative_to(root) or path in targets):
            raise ValueError("need fresh external roots")
        targets.append(path)
    created = []
    try:
        for path in targets:
            path.mkdir(mode=0o700)
            created.append(path)
            for name, (data, mode) in content.items():
                dest = path / name
                if data is None:
                    dest.mkdir(mode=mode)
                else:
                    dest.write_bytes(data)
                    dest.chmod(mode)
            (path / "TASK.txt").write_bytes(prompt)
            visible_inputs(workspace_inputs(path, context), pins, coverage)
    except Exception:
        for path in created:
            shutil.rmtree(path)
        raise
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--arm", choices=ARMS, required=True)
    args = parser.parse_args()
    try:
        print(prepare(args.root, args.destination, args.case, args.arm))
    except (ValueError, OSError) as e:
        parser.exit(1, f"Preparation stopped: {e}\n")


if __name__ == "__main__":
    main()
