"""Build independent host inputs for the playbook tests. Never execute evidence."""

import json


def chain(pin, refs, data):
    baseline, trace, patch, replay = refs
    base = data["base"]
    target = dict(revision=data["revision"], artifact=data["after"], diff=data["diff"])
    common = dict(kind="cli", surface=data["site"], preconditions=data["preconditions"],
                  environment=data["environment"], fixture=data["fixture"], clean=True)
    records = [
        dict(common, ref=baseline, revision=base, artifact=data["before"], cases=data["baseline"]),
        dict(ref=trace, previous=baseline, revision=base, site=data["site"],
             observed=data["observed"], cause=data["cause"]),
        dict(ref=patch, previous=trace, base=base, site=data["site"], **target),
        dict(common, ref=replay, previous=patch, baseline=baseline, revision=target["revision"],
             artifact=target["artifact"], cases=data["replay"], regressions=data["regressions"]),
    ]
    for record in records:
        record["status"] = "observed"
    if pin["playbook"] == "Refactoring":
        records[3]["resolution"] = dict(removed=True, observed=data["resolved"])
    return dict(source=dict(revision=base, artifact=data["before"]), target=target, records=records)


def synthetic(pin, refs):
    """Only for cursor, domain handoff and Craft controls. No runtime claim."""
    ok = dict(exit=0, output="ok", error="", state="present")
    bad = dict(exit=2, output="", error="invalid", state="absent")
    success = dict(input="valid", expected=ok, actual=ok)
    failure = dict(input="invalid", expected=bad, actual=bad)
    preserve = pin["playbook"] == "Refactoring"
    return chain(pin, refs, dict(
        base=pin["subject"].split("@")[1], revision="changed", after="e"*64, diff="d"*64, before="b"*64, site="example",
        preconditions="empty", environment="isolated", fixture="f"*64,
        baseline=[success, failure] if preserve else [dict(success, actual=bad)],
        replay=[success, failure] if preserve else [success],
        regressions=[dict(failure, input="missing")], observed="two calls", cause="redundant call",
        resolved="one call"))


def measured(pin, pair, expected, neighbor, cause, digest):
    def cases(group):
        return [dict(input=row["input"], expected=want.copy(), actual=row["actual"])
                for row, want in zip(pair[group], expected, strict=True)]

    baseline, replay = cases("baseline"), cases("replay")
    regression = pair["regression"]
    fixture, = {row["fixture"] for row in pair["baseline"] + pair["replay"] + [regression]}
    environment, = {row["environment"] for row in pair["baseline"] + pair["replay"] + [regression]}
    diff = digest(pair["patch"].encode())
    inputs = dict(
        base=pair["before"], revision=pair["after"], environment=environment, fixture=fixture, diff=diff,
        before=pair["before"], after=pair["after"], site=pair["site"],
        preconditions="clean verifier project" if pair["site"] == "request.py" else "ledger seeded",
        baseline=baseline, replay=replay, cause=cause,
        observed=json.dumps([case["trace"] for case in pair["baseline"]]),
        resolved=json.dumps([case["trace"] for case in pair["replay"]]),
        regressions=[dict(input=regression["input"], expected=neighbor, actual=regression["actual"])])
    refs = [digest(json.dumps(part, sort_keys=True).encode()) for part in
            (pair["baseline"], inputs["observed"], pair["patch"], [pair["replay"], regression])]
    return chain(pin, refs, inputs)
