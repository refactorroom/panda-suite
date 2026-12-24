#!/usr/bin/env python3
"""Prepare one blind task workspace; never sends grading answers to the agent."""

import argparse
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


def prepare_pair(case, pins, roots):
    """Prepare neutral tasks only. A trusted host separately supplies treatment context."""
    import hashlib
    import re
    if __name__ == '__main__':
        from evaluation_manifest import PINS
    else:
        from scripts.evaluation_manifest import PINS
    root = Path(__file__).resolve().parents[1]
    if 'specialist' not in allowed_arms(case) or 'baseline' not in allowed_arms(case):
        raise ValueError("requires comparable quality arms")
    if set(roots) != {'baseline','treatment'} or case["id"] != pins.get("case"):
        raise ValueError("invalid pair")
    source = fixture_source(root, case['fixture'])
    if re.search(r'(?i)\b(?:panda-[a-z]+|buddhist-method)\b',case["prompt"]):
        raise ValueError('quality prompt must be neutral')
    if any(Path(folder).is_symlink() for folder in roots.values()):
        raise ValueError('symlink destination')
    targets = [Path(folder).resolve() for folder in roots.values()]
    if any(p.exists() or p.is_relative_to(root) or p.is_relative_to(q)
           for p,q in [targets,targets[::-1]]):
        raise ValueError('overlapping or existing roots')
    prompt=(case['prompt']+'\n').encode()
    h=hashlib.sha256()
    for file in sorted(source.rglob('*')):
        if file.is_file() and '__pycache__' not in file.parts and file.suffix!='.pyc':
            h.update(file.relative_to(source).as_posix().encode()+b'\0'+hashlib.sha256(file.read_bytes()).digest())
    result=dict(pins,prompt=hashlib.sha256(prompt).hexdigest(),fixture=h.hexdigest())
    if not PINS<=result.keys() or any(result.get(k)!=v for k,v in pins.items()):
        raise ValueError('missing or changed comparison pins')
    for folder in targets:
        shutil.copytree(source,folder,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
        (folder/'TASK.txt').write_bytes(prompt)
    return result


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
