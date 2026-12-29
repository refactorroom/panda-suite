"""Compile local load edges separately from navigation and asset links."""

import argparse
import re
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import unquote

if __package__:
    from .catalog import read_json
else:
    from catalog import read_json

ROOT = Path(__file__).resolve().parents[1]


OWNERS = {"panda-lead", "panda-craft", "panda-setup"}
TRIGGERS = {
    "_principles/diff.md": "Wider diff or wrapper",
    "_principles/subtract.md": "Extra layer",
    "_principles/domain.md": "Invalid states",
    "_principles/edge.md": "External input",
    "_principles/behavior.md": "Brittle test",
    "_principles/artifact.md": "Proxy evidence",
    "_principles/crash.md": "Interrupted write",
    "_principles/context.md": "Bulk evidence",
}


def contained(path):
    # Paths are assembled only from canonical names beneath a resolved root.
    if path.resolve() != path or path.is_symlink():
        raise ValueError(f"unsafe copy path: {path}")
    return path


def principle_errors(root, rules):
    errors = []
    contracts = contained(root / "contracts")
    directory = contained(contracts / "_principles")
    if {p.name for p in directory.iterdir()} != {Path(k).name for k in TRIGGERS}:
        errors.append("principle inventory drift")
    bodies = set()
    for key in TRIGGERS:
        text = contained(contracts / key).read_text()
        lines = text.count("\n") + 1
        if lines >= 60:
            errors.append(f"{key}: {lines} lines, maximum 59")
        header = "---\ntier: principle\n---\n\n"
        if not text.startswith(header):
            errors.append(f"{key}: invalid principle header")
        body = text.removeprefix(header).strip()
        if (not re.fullmatch(r"[^.!?;\n]+\.", body) or "_principles" in body
                or " ".join(body.split()) in bodies):
            errors.append(f"{key}: expected one distinct purpose")
        if body:
            bodies.add(" ".join(body.split()))

    profile = root / "profiles.json"
    if profile.exists():
        profiles = read_json(profile)["profiles"]
        if any("_principles" in key for key in profiles):
            errors.append("private rules in public profiles")
        for row in profiles.values():
            if any(member not in rules or "_principles" in member for member in row["members"]):
                errors.append("public profile contains a non-skill")
    if not OWNERS <= rules.keys():
        errors.append("missing principle owner")
    for name, record in rules.items():
        folder = contained(root / "skills" / name)
        entry = contained(folder / "SKILL.md").read_text()
        expected = TRIGGERS if name in OWNERS else {}
        copies = [src for src in record["copies"] if src.startswith("_principles/")]
        if sorted(copies) != sorted(expected):
            errors.append(f"{name}: wrong principle copies")
        loads = record["loads"]
        for source, children in loads.items():
            for child, trigger in children.items():
                if "_principles" in child and (
                    source != "SKILL.md" or not child.startswith("references/")
                    or expected.get(child.removeprefix("references/")) != trigger
                ):
                    errors.append(f"{name}: untriggered read {child}")
        lines = entry.splitlines()
        if expected and not all(s in entry for s in (
            "Open a rule only when its trigger could change a choice. Skip routine reads.",
            "cite only rules that changed a decision, with local path,",
            "before → after and reason. Otherwise say “No principle changed a decision.”",
        )):
            errors.append(f"{name}: missing decision trigger policy")
        if unquote(entry).count("_principles/") != len(expected):
            errors.append(f"{name}: unexpected principle trigger")
        for key, trigger in expected.items():
            path = "references/" + key
            if (lines.count(f"- [{trigger}]({path})") != 1
                    or loads["SKILL.md"].get(path) != trigger):
                errors.append(f"{name}: missing trigger {key}")
        flat = " ".join(entry.split())
        if any(" ".join(body.split()) in flat for body in bodies):
            errors.append(f"{name}: duplicated principle body")
    return errors


def copy_resource(source, dest):
    data = contained(source).read_bytes()
    contained(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.read_bytes() == data:
        return
    # Replace rather than truncate an existing file with other hard links.
    temp = NamedTemporaryFile(dir=dest.parent, delete=False)
    path = Path(temp.name)
    try:
        with temp:
            temp.write(data)
        path.chmod(0o644)
        path.replace(dest)
    finally:
        path.unlink(missing_ok=True)


def check(root=ROOT, write=False):
    root = root.resolve()
    rules = read_json(contained(root / "contracts/resources.json"))
    for name in rules:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise ValueError(name)
    errors = principle_errors(root, rules)
    for name, record in rules.items():
        folder = root / "skills" / name
        for src in record["copies"]:
            helper = src == "domain_memory.py" and name in {"panda-plan", "panda-examine"}
            if name in ("buddhist-method", "panda-debugger") or not (
                helper or re.fullmatch(r"[a-z-]+\.md", src) or (name in OWNERS and src in TRIGGERS)
            ):
                raise ValueError(f"Invalid copy: {name}/{src}")
            source = contained(root / "contracts" / src)
            dest = contained(folder / ("scripts" if helper else "references") / src)
            if write and not errors:
                copy_resource(source, dest)
            if not dest.is_file() or dest.read_bytes() != source.read_bytes():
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
                if ((path != "SKILL.md" and "_principles/" in unquote(content))
                        or re.search(r"\b(?:open|read|load) (?:all |every )(?:eight )?(?:principles?|rules?)\b",
                                     " ".join(content.split()), re.I)):
                    errors.append(f"{name}: untriggered read in {path}")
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
