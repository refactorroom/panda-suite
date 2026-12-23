"""Compile local load edges separately from navigation and asset links."""

import argparse
import json
import re
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]


def check(root=ROOT, write=False):
    rules = json.loads((root / "contracts/resources.json").read_text())
    errors = []
    for name, record in rules.items():
        folder = root / "skills" / name
        if folder.is_symlink() or folder.parent != root / "skills" or name in (".", ".."):
            raise ValueError(name)
        for src in record["copies"]:
            if name in ("buddhist-method", "panda-debugger") or not re.fullmatch(
                r"[a-z-]+\.md", src
            ):
                raise ValueError(f"Invalid copy: {name}/{src}")
            data = (root / "contracts" / src).read_bytes()
            dest = folder / "references" / src
            if dest.is_symlink() or dest.parent.is_symlink():
                raise ValueError(dest)
            if write:
                dest.parent.mkdir(exist_ok=True)
                dest.write_bytes(data)
            if not dest.is_file() or dest.read_bytes() != data:
                errors.append(f"{name}: stale {src}")
        graph = record["loads"]
        if any(
            not isinstance(trigger, str) or not trigger.strip()
            for trigger in record["excluded"].values()
        ):
            errors.append(f"{name}: empty exclusion reason")
        try:
            list(TopologicalSorter(graph).static_order())
        except CycleError as exc:
            errors.append(f"{name}: load cycle {exc.args[1]}")
        reached = set()
        todo = ["SKILL.md"]
        while todo:
            path = todo.pop()
            if path in reached:
                continue
            reached.add(path)
            file = folder / path
            if (
                not file.resolve().is_relative_to(folder.resolve())
                or not file.is_file()
                or file.is_symlink()
                or ".." in Path(path).parts
            ):
                errors.append(f"{name}: missing or unsafe {path}")
                continue
            for child, trigger in graph.get(path, {}).items():
                if not trigger.strip():
                    errors.append(f"{name}: no trigger {child}")
                todo.append(child)
            if file.suffix == ".md":
                content = re.sub(r"```.*?```", "", file.read_text(), flags=re.S)
                for link in re.findall(
                    r"\]\(([^\s)]+)\)|`((?:references|templates|examples)/[^` ]+)`", content
                ):
                    target = unquote(link[0] or link[1])
                    if "://" in target:
                        continue
                    rel, _, anchor = target.partition("#")
                    q = (file.parent / rel).resolve() if rel else file.resolve()
                    if q.is_relative_to(folder.resolve()) and q.is_dir() and rel.endswith("/"):
                        continue
                    if not q.is_relative_to(folder.resolve()) or not q.is_file():
                        errors.append(f"{file}: missing {target}")
                        continue
                    local = q.relative_to(folder.resolve()).as_posix()
                    if anchor:
                        headings = re.findall(r"^#+ (.+)$", q.read_text(), re.M)
                        if anchor not in [
                            re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings
                        ]:
                            errors.append(f"{file}: broken anchor {target}")
                    if (
                        path == "SKILL.md"
                        and rel
                        and local not in graph.get(path, {})
                        and local not in record["excluded"]
                    ):
                        errors.append(f"{name}: undeclared {target}")
        files = {
            str(p.relative_to(folder))
            for p in folder.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"
        }
        for key in (files - reached - set(record["excluded"])) | (set(graph) - reached):
            errors.append(f"{name}: orphan {key}")
        for key in set(record["excluded"]) - files:
            errors.append(f"{name}: stale exclusion {key}")
    if set(rules) != {p.parent.name for p in (root / "skills").glob("*/SKILL.md")}:
        errors.append("resource catalog drift")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    problems = check(write=parser.parse_args().write)
    if problems:
        raise SystemExit("\n".join(problems))
    print("Standalone resources verified")
