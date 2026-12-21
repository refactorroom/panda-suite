"""Summarize an untrusted local checkpoint without forwarding any saved text."""

import json
import re
import sys

LIMIT = 65536
FIELDS = ("acceptance_criteria", "completed", "pending", "evidence", "failed_attempts")


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def reject_constant(_):
    raise ValueError


def inventory(raw, expected):
    if len(raw) > LIMIT or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", expected):
        raise ValueError
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject_constant)
    if not isinstance(data, dict) or data.get("task_id") != expected:
        raise ValueError
    version = data.get("schema_version")
    if type(version) is not int or version != 1:
        raise ValueError
    counts = {}
    for field in FIELDS:
        items = data.get(field)
        if not isinstance(items, list) or not all(isinstance(x, str) and x.strip() for x in items):
            raise ValueError
        counts[field] = len(items)
    if not counts["acceptance_criteria"]:
        raise ValueError
    return {"unverified_counts": counts}


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError
        print(json.dumps(inventory(sys.stdin.buffer.read(LIMIT + 1), sys.argv[1])))
    except (ValueError, RecursionError, OSError):
        print("Checkpoint refused.", file=sys.stderr)
        sys.exit(2)
