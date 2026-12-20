"""Extract one prompt from trusted reviewer Markdown without sharing its key."""

import argparse
from pathlib import Path
import re


def numbered(lines):
    entries = {}
    for line in lines:
        if not line.strip():
            continue
        match = re.fullmatch(r"([1-9][0-9]*)\. (\S.*)", line)
        if not match or int(match[1]) in entries:
            raise ValueError("Expected unique positive IDs and single-line entries")
        entries[int(match[1])] = match[2]
    if not entries:
        raise ValueError("Missing entries")
    return entries


def task(source: str, case_id: int) -> str:
    if not isinstance(source, str) or type(case_id) is not int or case_id < 1:
        raise ValueError("Expected Markdown and a positive integer ID")
    lines = source.splitlines()
    headings = [i for i, line in enumerate(lines) if line.lstrip().startswith("##")]
    expected = ["## Prompts", "## Reviewer key", "## Reviewer notes"]
    if len(headings) not in (2, 3) or [lines[i] for i in headings] != expected[:len(headings)]:
        raise ValueError("Invalid case sections")
    start, key, *notes = headings
    header = lines[:start]
    while header and not header[-1].strip():
        header.pop()
    first = next((i for i, line in enumerate(header) if line.lstrip().startswith(">")), None)
    if first is None or any(not line.startswith("> ") or not line[2:].strip()
                            for line in header[first:]):
        raise ValueError("Expected one trailing instruction block")
    instruction = " ".join(line[2:].strip() for line in header[first:])
    prompts = numbered(lines[start + 1:key])
    answers = numbered(lines[key + 1:notes[0] if notes else len(lines)])
    if prompts.keys() != answers.keys() or case_id not in prompts:
        raise ValueError("Mismatched or unknown case ID")
    return instruction + "\n\n" + prompts[case_id]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("case_id")
    args = parser.parse_args()
    try:
        if not re.fullmatch("[1-9][0-9]*", args.case_id):
            raise ValueError("Invalid ID")
        result = task(args.source.read_text(encoding="utf-8"), int(args.case_id))
    except (OSError, ValueError):
        parser.error("Cannot extract task. Check the file, format and case ID.")
    print(result)


if __name__ == "__main__":
    main()
