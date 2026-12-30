"""Bind both Node 20 regression runs to the packed validator receipt."""

import hashlib
import json
from pathlib import Path
import re
import sys

# Reviewed Node 20 TAP identities from tests/*.test.js, including the
# consumer children. Reconcile each change to the source before updating.
# Hash the ordered "ok" rows with indentation, numbering and final LF.
CASE_DIGEST = "9b0c21f3e0a53ef854f870144cc0aa88cced2b00952d9489bbfe7b2100bd6c22"
BASE_DIGEST = "863e2e67f1bb6a80baaac5203bbb495b2acde0a1ea8f80164fd4b5996b332af2"
PREVIOUS_DIGEST = "c7ecf1d1bd310357b0974f128d5a1f907c24f5deaeb8b42ea5253f47a327f780"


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
    if hashlib.sha256(("\n".join(passed) + "\n").encode()).hexdigest() != CASE_DIGEST:
        raise ValueError("unexpected regression case inventory")
    if ("Set PANDA_BASE_TGZ" in tap or
            re.findall(r"^# Base SHA-256.*$", tap, re.M) != ["# Base SHA-256 " + BASE_DIGEST]):
        raise ValueError("missing or wrong v2.2.0 regression package")
    if ("Set PANDA_PREVIOUS_TGZ" in tap or
            re.findall(r"^# Previous SHA-256.*$", tap, re.M) != ["# Previous SHA-256 " + PREVIOUS_DIGEST]):
        raise ValueError("missing or wrong v2.3.0 regression package")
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
    command, platform, folder = sys.argv[1:]
    run(command, platform, Path(folder))
