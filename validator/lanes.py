"""Bind both Node 20 regression runs to the packed validator receipt."""

import hashlib
import json
from pathlib import Path
import re
import sys

# Reviewed TAP identities from tests/*.test.js, including the eight consumer
# children. Names and order only, so any supported Node gives the same value.
# Check a local run with `cases` and reconcile each change to the source before updating.
# Hash the ordered "ok" rows with indentation, numbering and final LF.
CASE_DIGEST = "c4fd7ba30bbfba94edf8c93ae6bd30339c72b9e44cc7c951ba744cbd5dfe7063"
BASE_DIGEST = "863e2e67f1bb6a80baaac5203bbb495b2acde0a1ea8f80164fd4b5996b332af2"


def results(tap, target):
    marker = ("PANDA_VALIDATOR_EXERCISED " + target if target else
              "No packaged runtime supplied. Only absent-component and Node-only checks ran.")
    if (not tap.startswith("TAP version 13\n")
            or re.search(r"^ *(?:Bail out!|not ok\b)| # (?:SKIP|TODO)\b", tap, re.M | re.I)
            or re.findall(r"^# (?:PANDA_VALIDATOR_EXERCISED|No packaged runtime).*$", tap, re.M)
            != ["# " + marker]):
        raise ValueError("invalid regression run or runtime marker")

    # Node counts the consumer's nested tests in the total, outside the top-level plan.
    names, passed = [], []
    nested, planned = 0, False
    for line in tap.splitlines():
        if re.match(r"^ +ok\b", line):
            nested += 1
            if planned or not line.strip().startswith(f"ok {nested} - "):
                raise ValueError("invalid nested result sequence")
            passed.append(line)
        elif re.match(r"^ +\d+\.\.", line):
            if planned or not nested or line.strip() != f"1..{nested}":
                raise ValueError("invalid nested plan")
            planned = True
        elif re.match(r"^ok\b", line):
            if bool(nested) != planned or not line.startswith(f"ok {len(names) + 1} - "):
                raise ValueError("invalid result sequence")
            name = line.split(" - ", 1)[1]
            if name == "packed CLI consumer contract" and not planned:
                raise ValueError("missing consumer cases")
            nested, planned = 0, False
            names.append(name)
            passed.append(line)
    if (nested or "packed CLI consumer contract" not in names
            or "offline packed CLI validates without a system Python" not in names
            or re.findall(r"^\d+\.\..*$", tap, re.M) != [f"1..{len(names)}"]):
        raise ValueError("incomplete full regression run")
    summary = {"tests": len(passed), "pass": len(passed), "suites": 0, "fail": 0,
               "cancelled": 0, "skipped": 0, "todo": 0}
    for label, count in summary.items():
        if re.findall(rf"^# {label}\b.*$", tap, re.M) != [f"# {label} {count}"]:
            raise ValueError("invalid regression count for " + label)
    found = hashlib.sha256(("\n".join(passed) + "\n").encode()).hexdigest()
    if found != CASE_DIGEST:
        raise ValueError(f"unexpected regression case inventory {found}. Review the added, "
                         "removed or renamed tests before updating CASE_DIGEST")
    if ("Set PANDA_BASE_TGZ" in tap or
            re.findall(r"^# Base SHA-256.*$", tap, re.M) != ["# Base SHA-256 " + BASE_DIGEST]):
        raise ValueError("missing or wrong v2.2.0 regression package")
    return passed


def run(action, target, proof):
    receipt = (proof / "receipt.json").read_bytes()
    if json.loads(receipt)["target"] != target:
        raise ValueError("wrong receipt target")
    plain = (proof / "node-only.tap").read_bytes()
    bundled = (proof / "bundled.tap").read_bytes()
    tests = results(plain.decode(), None)
    if tests != results(bundled.decode(), target):
        raise ValueError("different regression cases")
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in
              [("receipt.json", receipt), ("node-only.tap", plain), ("bundled.tap", bundled)]}
    expected = dict(target=target, tests=len(tests), sha256=hashes)
    path = proof / "lanes.json"
    if action == "record":
        with path.open("x") as out:
            json.dump(expected, out, indent=2)
            out.write("\n")
    elif action != "check" or json.loads(path.read_bytes()) != expected:
        raise ValueError("regression evidence changed")


if __name__ == "__main__":
    if sys.argv[1:2] == ["cases"]:
        _, transcript = sys.argv[1:]
        print(f"{len(results(Path(transcript).read_text(), None))} reviewed cases")
    else:
        command, platform, folder = sys.argv[1:]
        run(command, platform, Path(folder))
