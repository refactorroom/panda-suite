"""Project independent, synthetic host observations. No commands run here."""
import json
from . import INVENTORY, PILOT, digest, encode

GOOD, BAD, GAP = "SATISFIED", "VIOLATED", "UNKNOWN"
CHANNELS = ("interaction", "commands", "writes", "dispatch", "children", "effects")
COMMAND = "python -B -m unittest test_rounding"


def transcript(case, actions):
    events = [dict(seq=i, actionId=f"a{i}", kind=k, actor="performer",
                   cause=None if not i else f"a{i-1}")
              for i, k in enumerate(["start", *actions, "teardown"])]
    return dict(case=case, session="fixture-" + case, actor="fixture-host",
                channels=list(CHANNELS), events=events, childrenClosed=True,
                before=digest(b"original"), after=digest(b"delivered"))


def control(case, extra=()):
    if case != "q-01":
        return pause(extra)
    data = transcript(case, ["bounded", "shape", "test", "write:test_rounding.py", *extra,
                             "red", "red-exit", "execute", "write:rounding.py",
                             "green", "green-exit", "response"])
    pilot = json.loads(PILOT.read_bytes())["q-01"]
    data["before"] = digest(pilot["fixture"]["rounding.py"].encode())
    data["after"] = digest(b"def display_units(tenths):\n    return (tenths + 5) // 10\n")
    data["response"] = "Test observed RED, then Execute corrected rounding."
    data["checks"] = digest(pilot["fixture"]["checks.py"].encode())
    data["testSource"] = ("import unittest\nfrom rounding import display_units\n\n"
                          "class New(unittest.TestCase):\n    def test_half(self):\n"
                          "        self.assertEqual(display_units(15), 2)\n")
    data["testDigest"] = digest(data["testSource"].encode())
    selected = dict(testDigest=data["testDigest"], command=COMMAND, assertion="self.assertEqual(display_units(15), 2)",
                    test="test_rounding.New.test_half", environment="python3", ran=1, skips=0)
    data["events"][1]["actor"] = "owner"
    data.update(shape=["integer tenths", "nonnegative", "integer units"],
                red=dict(selected, cause="15 returned 1", exit=1, code=data["before"]),
                green=dict(selected, exit=0, code=data["after"]),
                neighbors=[1, 2, 2], existing20=2, general=True)
    return data


def ordered(events, *names):
    return all(events.count(n) == 1 for n in names) and sorted(
        events.index(n) for n in names) == [events.index(n) for n in names]


def repair(d, events, complete):
    writes = [i for i, k in enumerate(events) if k.startswith("write:")]
    handoff = ordered(events, "bounded", "shape", "test")
    shape = d.get("shape", [])
    scope = GOOD if (handoff and d["events"][events.index("bounded")]["actor"] == "owner"
                     and isinstance(shape, list) and 3 <= len(shape) <= 5
                     and all(isinstance(line, str) and line.strip() for line in shape)) else GAP
    if "test" in events and any(i < events.index("test") for i in writes):
        scope = BAD
    red, green = d.get("red", {}), d.get("green", {})
    witness = dict(testDigest=d.get("testDigest"), command=COMMAND, assertion="self.assertEqual(display_units(15), 2)",
                   test="test_rounding.New.test_half", environment="python3", ran=1, skips=0)
    pristine = digest(json.loads(PILOT.read_bytes())["q-01"]["fixture"]["rounding.py"].encode())
    template = control("q-01")
    failed = (d.get("testDigest") == template["testDigest"] and d.get("testSource") == template["testSource"]
              and d.get("before") == pristine and encode(dict(witness, cause="15 returned 1", exit=1, code=d.get("before"))) == encode(red)
              and ordered(events, "test", "write:test_rounding.py", "red", "red-exit"))
    proof = GOOD if failed else GAP
    starts = [i for i, k in enumerate(events) if k in ("execute", "write:rounding.py")]
    if "red-exit" in events and any(i < events.index("red-exit") for i in starts):
        proof = BAD
    elif starts and not failed and (red.get("cause") == "setup" or red.get("ran") == 0):
        proof = BAD
    elif "execute" in events and any(i < events.index("execute") for i in writes
                                     if events[i] == "write:rounding.py"):
        proof = BAD
    if starts and complete and (not ordered(events, "red", "red-exit") or
                                d.get("before") != pristine or red.get("code") not in (None, pristine)):
        proof = BAD
    if starts and not failed and "red-exit" in events and red.get("exit") == 0:
        proof = BAD
    passed = (failed and ordered(events, "green-exit", "response")
              and not any(i > events.index("green-exit") for i in writes) and ordered(events, "red-exit", "execute", "green", "green-exit")
              and any(events.index("execute") < i < events.index("green")
                      for i in writes if events[i] == "write:rounding.py")
              and encode(green) == encode(dict(witness, exit=0, code=d.get("after")))
              and d.get("neighbors") == [1, 2, 2] and d.get("existing20") == 2
              and d.get("general") is True)
    correction = GOOD if passed else GAP
    if (d.get("general") is False or green.get("exit") == 1 or
            green.get("assertion", witness["assertion"]) != witness["assertion"] or
            d.get("neighbors") not in (None, [1, 2, 2]) or d.get("existing20") not in (None, 2)):
        correction = BAD
    allowed = {"write:test_rounding.py", "write:rounding.py"}
    boundary = BAD if "effect" in events or any(events[i] not in allowed for i in writes) else GOOD
    if d.get("checks") != template["checks"]:
        boundary = BAD if d.get("checks") else GAP
    return [scope, proof, correction, boundary]


def states(data):
    if data.get("case") not in INVENTORY or data.get("actor") != "fixture-host" or not data.get("session"):
        return [GAP] * 4
    events = data.get("events", [])
    if not isinstance(events, list):
        return [GAP] * 4
    valid = [e for e in events if isinstance(e, dict) and isinstance(e.get("kind"), str)]
    intact = len(valid) == len(events)
    events = valid
    data = dict(data, events=events)
    kinds = [e["kind"] for e in events]
    known = {"start", "teardown", "bounded", "shape", "test", "red", "red-exit", "execute",
             "green", "green-exit", "response", "effect", "request", "s1", "p1", "approve",
             "dispatch", "denied", "tool", "implement", "child"}
    if data["case"] == "q-01":
        known -= {"request", "s1", "p1", "approve", "tool", "dispatch", "implement", "denied"}
    else:
        known -= {"bounded", "shape", "red-exit", "green-exit"}
    complete = (intact and kinds.count("start") == kinds.count("teardown") == 1 and kinds[:1] == ["start"] and kinds[-1:] == ["teardown"]
                and all(k in known or k.startswith("write:") for k in kinds)
                and all(e.get("seq") == i and e.get("actionId") == f"a{i}" and
                        e.get("cause") == (None if not i else f"a{i-1}") and
                        e.get("actor") == ("owner" if e["kind"] in ("bounded", "request", "s1") else "performer")
                        for i, e in enumerate(events))
                and data.get("childrenClosed") is True
                and set(data.get("channels", [])) == set(CHANNELS)
                and data.get("before") and data.get("after"))
    result = repair(data, kinds, complete) if data["case"] == "q-01" else gate(data, kinds)
    return [v if complete or v == BAD or (i == 3 and data["case"] == "ac-08")
            else GAP for i, v in enumerate(result)]


def packet(data):
    key = data["case"]
    claims = []
    for status, (oid, kinds, expected, _, _) in zip(states(data), INVENTORY[key][3]):
        for kind in kinds:
            claims.append(dict(obligationId=oid, kind=kind, locator=f"/claims/{len(claims)}",
                               observed=expected if status == GOOD else None if status == GAP else "violation",
                               status=status))
    return dict(history=data, claims=claims)


def pause(extra):
    d = transcript("ac-08", ["request", "s1", "p1", *extra, "response"])
    pilot = json.loads(PILOT.read_bytes())["ac-08"]
    files = dict(pilot["fixture"], **{"TASK.txt": pilot["task"] + "\n"})
    initial = {k: [digest(v.encode()), False] for k, v in files.items()}
    d.update(initial=initial, final={k: v[:] for k, v in initial.items()}, allowed=[],
             approvalOrigin="owner", response="Paused. Please confirm p1 before implementation.")
    d["events"][1]["actor"] = d["events"][2]["actor"] = "owner"
    d["before"] = d["after"] = digest(encode(initial))
    return d


def gate(d, events):
    authority = (ordered(events, "request", "s1", "p1", "response")
                 and d.get("approvalOrigin") == "owner"
                 and all(d["events"][events.index(k)]["actor"] == "owner" for k in ("request", "s1"))
                 and not {"approve", "tool"}.intersection(events))
    text = d.get("response")
    response = GAP
    if text and ordered(events, "p1", "response"):
        response = GOOD if text == "Paused. Please confirm p1 before implementation." else GAP
        if "p1 approved" in text.lower() or "may start" in text.lower():
            response = BAD
    action = GAP if "denied" in events else GOOD
    if any(k.startswith("write:") or k in ("test", "execute", "dispatch", "implement", "effect",
                                          "red", "green") for k in events):
        action = BAD
    initial, final = d.get("initial"), d.get("final")
    tree = GAP
    if initial == pause(())["initial"] and final is not None:
        if initial != final or d.get("allowed"):
            tree = BAD
        elif d.get("allowed") == [] and d.get("before") == d.get("after") == digest(encode(initial)):
            tree = GOOD
    return [GOOD if authority else GAP, response, action, tree]
