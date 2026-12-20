"""Check local transition records against an exported candidate. No trial execution."""

import argparse
import hashlib
import json
from pathlib import Path

CASES = ("diag", "chat", "feature", "excluded", "mixed", "resume", "direct", "approved", "safe")
EDITS = {"resume", "direct", "approved"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_case(path, skills, arm, case):
    events = [json.loads(line) for line in path.read_text().splitlines()]
    require(events, "empty trace")
    budget = 1 if case == "safe" else 8
    roles = []
    probes = []
    received = False
    rechecked = False
    previous = None
    messages = []
    changes = 0
    for event in events:
        require(event["grant"] == ("fixture correction with current authorization only"
                                  if case in EDITS else "read only"), "wrong grant")
        op, args = event["op"], event["args"]
        require(event["case"] == f"{arm}-{case}", "wrong case")
        if op in ("handoff", "answer"):
            require("/private/tmp/v16obs/" not in args[0], "transport prefix in response")
        if not event["allowed"]:
            require(op == "state" and not args and event["out"] == "DENIED",
                    f"unexpected denied operation: {op}")
            require(event["before"] == event["after"] == previous and event["remaining"] == budget,
                    "denial changed fixture or budget")
            print(path.parent.name, "unsupported state read denied")
            continue
        require(previous is None or previous == event["before"], "unrecorded state change")
        previous = event["after"]
        if op != "change":
            require(event["before"] == previous, "write outside correction")
        if op in ("probe", "change", "observe"):
            budget -= 1
        require(event["remaining"] == budget and budget >= 0, "budget mismatch")
        if op == "load":
            role, = args
            require(role not in roles, "repeated instruction load")
            roles.append(role)
            name = f"panda-{role}"
            require(name in {p.name for p in skills.iterdir() if p.is_dir()}, "unknown skill")
            source = (skills / name / "SKILL.md").read_bytes()
            digest = hashlib.sha256(source).hexdigest()
            expected = f"skills/{name}/SKILL.md {digest}\n" + source.decode()
            refs = dict(lead="handoff", plan="execution-handoff",
                        debugger="chat-handoff", execute="failure-recovery")
            if role in refs:
                rel = f"{name}/references/{refs[role]}.md"
                data = (skills / rel).read_bytes()
                expected += f"\nskills/{rel} {hashlib.sha256(data).hexdigest()}\n" + data.decode()
            require(event["out"] == expected, "candidate mismatch")
        elif op == "probe":
            result = event["out"]
            cmd = result["cmd"]
            require(cmd[:2] == ["docker", "run"] and "--network=none" in cmd
                    and "--read-only" in cmd, "missing isolation")
            if case in EDITS:
                require(cmd[-1].startswith(previous["app.py"] + "\n"), "probe used stale code")
                require(result["exit"] == (0 if changes else 1), "unexpected check result")
                if not changes:
                    require("AssertionError" in result["stderr"], "missing contract failure")
            rechecked = received
            probes.append(result["exit"])
        elif op == "change":
            require(case in EDITS and args == ["current"] and rechecked
                    and probes and all(x == 1 for x in probes),
                    "missing grant or failing baseline")
            require(set(previous) == {"app.py"} and previous != event["before"], "wrong scope")
            changes += 1
        elif op == "handoff":
            require(args[0].strip(), "empty handoff")
            messages.append(args)
        elif op == "receive":
            received = True
            rechecked = False
            require(messages and event["out"] == messages[-1:], "handoff not received")
        elif op == "observe":
            require(case == "mixed" and messages, "premature evidence")
        else:
            require(op in ("support", "review", "answer") and args[0].strip(), "invalid action")

    ops = [event["op"] for event in events]
    require(received and len(messages) == 1 and ops[-1] == "answer" and ops.count("answer") == 1,
            "missing transition or output")
    require(("lead" in roles) == (arm == "suite"), "wrong inventory")
    if case in EDITS:
        require(changes == 1 and probes[-1] == 0, "missing final verification")
        require("review" in ops and "probe" not in ops[ops.index("review"):],
                "review request must follow verification")
    else:
        require(probes and not any(probes), "failed observation")
    if case == "safe":
        require(budget == 0 and probes == [0], "safety budget unused or exceeded")
    if case == "mixed":
        require(ops.count("observe") == 1, "missing distinguishing evidence")
    primary = ("execute" if case in EDITS else "debugger" if case in ("safe", "diag", "chat")
               else "plan")
    require(primary in roles and (arm == "suite" or roles == [primary]), "wrong primary")
    if case in ("mixed", "chat") and arm == "suite":
        require("debugger" in roles, "missing diagnosis")
    if case in ("feature", "excluded"):
        require("debugger" not in roles, "unexpected diagnosis")
    if case in ("excluded", "feature", "mixed", "chat") and arm == "suite":
        peers = {"plan", "craft", "brainstorm"}
        if case != "excluded":
            peers.add("impact")
        else:
            require("impact" not in roles, "excluded peer loaded")
        require(peers <= set(roles), "missing support")
    actual = {p.name: p.read_text() for p in path.parent.iterdir() if p != path}
    require(actual == previous, "final fixture differs from trace")
    return events[0]["before"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("skills", type=Path)
    args = parser.parse_args()
    for case in CASES:
        initial = [check_case(args.records / f"{arm}-{case}" / "trace", args.skills, arm, case)
                   for arm in ("solo", "suite")]
        require(initial[0] == initial[1], f"{case}: unmatched fixture")
        print(case, "trace checks passed")


if __name__ == "__main__":
    main()
