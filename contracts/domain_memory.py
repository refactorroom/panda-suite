"""Preview one project record. Publishing requires settlement and a reviewed preimage."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import unicodedata

FIELDS = ("identifier", "context", "owner", "en", "th", "avoid", "definition", "source")
HEADER = "| ID | Bounded context | Owner | English | ไทย | Avoid (locale) | Definition | Source |"
SECTIONS = dict(context="Context", decision="Decision", rejected="Alternatives Rejected",
                consequences="Consequences")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate field")
    return result


def local(root, name):
    require(isinstance(name, str) and name.strip() and "\\" not in name
            and not name.startswith("/") and ":" not in name
            and all(p.casefold() not in ("", ".", "..", ".git") for p in name.split("/")),
            "expected a project-relative path")
    path = root / name
    require(path.resolve() == path and not path.is_symlink(), "unsafe project path")
    return path


def destination(root, term):
    config = local(root, ".panda/config.json")
    settings = json.loads(config.read_bytes(), object_pairs_hook=unique) if config.exists() else {}
    require(isinstance(settings, dict), "invalid project config")
    key = "glossary_path" if term else "adr_dir"
    if key in settings:
        path = local(root, settings[key])
        require(not term or path.suffix.lower() == ".md", "expected a Markdown glossary")
        return path
    names = (("GLOSSARY.md", "glossary.md", "docs/glossary.md", "docs/GLOSSARY.md")
             if term else ("docs/adr", "docs/decisions", "decisions", "adr"))
    existing = []
    for name in names:
        path = local(root, name)
        if path.exists() and not any(path.samefile(other) for other in existing):
            existing.append(path)
    require(len(existing) <= 1, "ambiguous convention, specify project path")
    return existing[0] if existing else root / names[0]


def clean(text):
    require(isinstance(text, str) and text.strip() and text == text.strip()
            and len(text.splitlines()) == 1 and not any(ord(c) < 32 for c in text),
            "expected a nonempty single line")
    return text


def norm(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def glossary(path, item):
    require(set(item) == {"kind", *FIELDS}, "term requires " + ", ".join(FIELDS))
    values = [clean(item[k]) for k in FIELDS]
    require(not any("|" in s for s in values), "invalid table cell")
    require(re.fullmatch(r"[\w$]+(?:[.:/]+[\w$]+)*", values[0]) and norm(values[0]) != "unknown",
            "canonical code identifier required")
    require(not re.search(r"[.!?]\s+\S|[。！？].", values[6]), "expected one sentence")
    old = path.read_bytes() if path.exists() else None
    lines = (old or b"").decode("utf-8").splitlines(keepends=True)
    row = "| " + " | ".join(values) + " |"
    start = [i for i, s in enumerate(lines) if s.strip() == HEADER]
    require(len(start) <= 1, "multiple glossary tables")
    if not start:
        require(not any("|" in s or (s.strip() and not s.startswith("# ")) for s in lines),
                "preserve custom glossary and reconcile manually")
        prefix = (old or b"# Glossary").decode().rstrip("\r\n")
        text = prefix + "\n\n" + HEADER + "\n|" + " --- |" * len(FIELDS) + "\n" + row + "\n"
    else:
        end = start[0] + 1
        require(end < len(lines) and re.fullmatch(r"\|(?:\s*:?-{3,}:?\s*\|){8}", lines[end].strip()),
                "invalid glossary table")
        end += 1
        match = None
        while end < len(lines) and lines[end].lstrip().startswith("|"):
            cells = [s.strip() for s in lines[end].strip().strip("|").split("|")]
            require(len(cells) == len(FIELDS), "invalid glossary row")
            if norm(cells[1]) == norm(values[1]) and any(
                norm(cells[i]) == norm(values[i]) and norm(values[i]) != "unknown" for i in (0, 3, 4)
            ):
                require(match is None and all(cells[i] == values[i] for i in (0, 3, 6))
                        and cells[4] in ("unknown", values[4]), "conflicting contextual term")
                match = end
            end += 1
        require(not any("|" in s for s in lines[:start[0]] + lines[end:]),
                "ambiguous glossary, reconcile manually")
        if match is None:
            if not lines[end - 1].endswith("\n"):
                lines[end - 1] += "\n"
            lines.insert(end, row + "\n")
        else:
            lines[match] = row + lines[match][len(lines[match].rstrip("\r\n")):]
        text = "".join(lines)
    return path, old, text


def decision(root, folder, item):
    require(set(item) - {"supersedes"} == {"kind", "slug", *SECTIONS},
            "adr requires slug, context, decision, rejected, consequences and optional supersedes")
    slug = clean(item["slug"])
    require(re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", slug), "invalid decision slug")
    numbers, occupied = {}, {}
    for file in folder.iterdir() if folder.exists() else ():
        m = re.fullmatch(r"([0-9]+)[-_ ](.+)\.md", file.name, re.I)
        require(m or not re.match(r"[0-9]+.*\.md$", file.name, re.I),
                "unsupported numbering, reconcile manually")
        if m:
            number, key = int(m[1]), m[2].casefold()
            require(number not in numbers and key not in occupied, "occupied ADR number or slug")
            path = local(root, file.relative_to(root).as_posix())
            require(path.is_file(), "invalid decision file")
            numbers[number] = occupied[key] = path
    path = occupied.get(slug)
    if path is None:
        number = max(numbers, default=0) + 1
        require(number <= 9999, "ADR sequence exhausted")
        path = folder / f"{number:04d}-{slug}.md"
    text = f"# {path.stem}\n\nStatus: Accepted\n"
    if "supersedes" in item:
        prior = clean(item["supersedes"])
        require(re.fullmatch("[0-9]{4}", prior) and int(prior) in numbers
                and int(prior) < int(path.name[:4]), "unknown or invalid predecessor")
        target = numbers[int(prior)]
        require(re.fullmatch(r"[\w.-]+", target.name), "unsupported predecessor link")
        text += f"\nSupersedes [{prior}]({target.name})\n"
    for field, title in SECTIONS.items():
        text += f"\n## {title}\n\n{clean(item[field])}\n"
    for candidate in ([path] if slug in occupied else numbers.values()):
        raw = candidate.read_bytes()
        existing = raw.decode("utf-8")
        if existing.replace("\r\n", "\n").partition("\n")[2] == text.partition("\n")[2]:
            return candidate, raw, existing
    require(slug not in occupied, "ADR is immutable, use a new slug and supersedes")
    return path, None, text


def publish(root_fd, relative, old, data):
    """Stay under directory descriptors and publish only complete files."""
    fd = os.dup(root_fd)
    temp = ".domain-" + secrets.token_hex(12)
    try:
        for part in relative.parts[:-1]:
            try:
                os.mkdir(part, dir_fd=fd)
            except FileExistsError:
                pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        out = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=fd)
        try:
            with os.fdopen(out, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            name = relative.name
            if old is None:
                os.link(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
            else:
                with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd), "rb") as source:
                    require(source.read() == old, "changed glossary")
                    os.chmod(temp, os.fstat(source.fileno()).st_mode & 0o777, dir_fd=fd)
                os.replace(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
                temp = None
        finally:
            if temp:
                os.unlink(temp, dir_fd=fd)
    finally:
        os.close(fd)


def settle(root, item, *, accepted=False, write=None):
    root = Path(root).resolve(strict=True)
    require(root.is_dir() and isinstance(item, dict) and item.get("kind") in ("term", "adr"),
            "expected project directory and one term or adr")
    apply = accepted is True and write is not None
    fd = None
    try:
        if apply:
            import fcntl
            fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            fcntl.flock(fd, fcntl.LOCK_EX)
        term = item["kind"] == "term"
        dest = destination(root, term)
        path, old, text = glossary(dest, item) if term else decision(root, dest, item)
        location = path.relative_to(root)
        data = text.encode()
        token = hashlib.sha256(json.dumps([str(path), None if old is None else old.decode(), text],
                                          ensure_ascii=False).encode()).hexdigest()
        result = dict(path=location.as_posix(), preimage=token, status="pending", draft=text)
        if old == data:
            result.update(status="unchanged")
        elif apply:
            require(write == token, "stale preview, reconcile and review again")
            require(term or old is None, "cannot replace an existing ADR")
            publish(fd, location, old, data)
            result.update(status="written")
        elif not term:
            result["draft"] = text.replace("Status: Accepted", "Status: Proposed", 1)
        return result
    finally:
        if fd is not None:
            os.close(fd)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="JSON stdin: kind=term with " + ", ".join(FIELDS)
        + " or kind=adr with slug, context, decision, rejected, consequences and optional supersedes (NNNN).",
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("--accepted", action="store_true")
    parser.add_argument("--write", metavar="PREIMAGE")
    args = parser.parse_args()
    try:
        print(json.dumps(settle(args.root, json.load(sys.stdin, object_pairs_hook=unique),
                                accepted=args.accepted, write=args.write), ensure_ascii=False))
    except (OSError, ValueError, ImportError) as exc:
        parser.exit(1, f"Persistence pending: {exc}\n")
