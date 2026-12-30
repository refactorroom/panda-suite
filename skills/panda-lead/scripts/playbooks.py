"""Render and replay Lead checklists offline. No dispatch, writes or grant discovery."""

import argparse
import hashlib
from pathlib import Path
import re


SOURCE = Path(__file__).resolve().parents[1] / "references/playbooks.md"
LENGTHS = {"Investigation": 4, "Bug Fix": 6, "Feature": 6, "Refactoring": 6,
           "Security Review": 4, "Documentation": 5, "Release": 6}
CODING = {"Bug Fix", "Feature", "Refactoring"}
CHANGES = CODING | {"Documentation"}


def text(value):
    return isinstance(value, str) and bool(value.strip()) and value.splitlines() == [value]


def reason(value):
    return (text(value) and len(value.split()) >= 2
            and " ".join(value.casefold().split()).strip(".") not in {
                "not applicable", "not needed", "no reason", "no ui", "<concrete reason>"})


def select(owner, title, subject):
    """Build the first event from a trusted explicit selection and task@revision."""
    if owner != "panda-lead" or title is None:
        return None
    if not isinstance(title, str) or title not in LENGTHS or not isinstance(subject, str) or not re.fullmatch(
            r"[A-Za-z0-9._-]+@[A-Za-z0-9._-]+", subject):
        raise ValueError("expected a known playbook and task@revision")
    data = SOURCE.read_bytes()
    rows = [line.split(" | ") for line in data.decode().splitlines() if line.startswith("| ")]
    templates = {}
    for name, body in rows[2:]:
        if not body.endswith(" |"):
            raise ValueError("invalid template row")
        steps = body[:-2].split(" → ")
        name = name.removeprefix("| ")
        if (name in templates or len(steps) != LENGTHS.get(name)
                or len(set(steps)) != len(steps) or not all(map(text, steps))):
            raise ValueError("invalid playbook source")
        templates[name] = steps
    if templates.keys() != LENGTHS.keys():
        raise ValueError("incomplete playbook source")
    return {"playbook": title, "subject": subject, "sha256": hashlib.sha256(data).hexdigest(),
            "checkpoints": templates[title]}


def markdown(pin):
    lines = [f"### {pin['playbook']} ({pin['subject']})", f"SHA-256: {pin['sha256']}", ""]
    return "\n".join(lines + ["- [ ] " + label for label in pin["checkpoints"]])


def _history(pin, events):
    if not isinstance(events, list) or not events or events[0] != pin:
        raise ValueError("reconcile selection, source digest and first list")
    labels = pin["checkpoints"].copy()
    outcomes = []
    for event in events[1:]:
        if not isinstance(event, dict):
            raise ValueError("invalid event")
        if set(event) == {"reopen"}:
            step = event["reopen"]
            if type(step) is not int or not 1 <= step <= len(outcomes):
                raise ValueError("reopen a recorded checkpoint")
            # Only the active outcomes change. Keep all events and task labels.
            del outcomes[step - 1:]
            continue
        if set(event) == {"append"}:
            label = event["append"]
            if not text(label) or label != label.strip() or label.casefold() in {s.casefold() for s in labels}:
                raise ValueError("empty or duplicate task")
            labels.append(label)
            continue
        if (type(event.get("step")) is not int or event["step"] != len(outcomes) + 1
                or event["step"] > len(labels)
                or set(event) not in ({"step", "evidence"}, {"step", "skip"})):
            raise ValueError("expected the next checkpoint and one outcome")
        if "skip" in event and not reason(event["skip"]):
            raise ValueError("give a concrete reason for inapplicability")
        outcomes.append(event)
    return labels, outcomes


def _digest(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)


def _result(value):
    return (isinstance(value, dict) and set(value) == {"exit", "output", "error", "state"}
            and type(value["exit"]) is int and value["exit"] >= 0
            and all(isinstance(value[k], str) for k in ("output", "error", "state")))


def _cases(rows):
    return (isinstance(rows, list) and bool(rows)
            and all(isinstance(row, dict) and set(row) == {"input", "expected", "actual"}
                    and text(row["input"])
                    and _result(row.get("expected")) and _result(row.get("actual")) for row in rows)
            and len({row["input"] for row in rows}) == len(rows))


def _runtime_gap(title, subject, runtime, index, pointer):
    """Validate the host's observed prefix. Never interpret an input as a command."""
    records = runtime.get("records") if isinstance(runtime, dict) else None
    if not isinstance(records, list) or len(records) < index or len(records) > 4:
        return "missing runtime observations"
    first, row = records[0], records[index - 1]
    if (not isinstance(row, dict) or row.get("ref") != pointer or row.get("status") != "observed"
            or any(prior["ref"] == pointer for prior in records[:index - 1])):
        return "missing, inconclusive or reused observation"
    if index > 1 and row.get("previous") != records[index - 2]["ref"]:
        return "broken evidence link"

    if index == 1:
        if (row.get("kind") not in ("cli", "api", "browser", "application")
                or not all(text(row.get(k)) for k in ("surface", "preconditions", "environment"))
                or row.get("clean") is not True or not _digest(row.get("fixture"))
                or not _digest(row.get("artifact")) or row.get("revision") != subject.split("@")[1]
                or runtime.get("source") != {k: row[k] for k in ("revision", "artifact")}
                or not _cases(row.get("cases"))):
            return "incomplete real baseline"
        cases = row["cases"]
        deviations = [case for case in cases if case["expected"] != case["actual"]]
        if title == "Refactoring":
            if deviations or {case["actual"]["exit"] == 0 for case in cases} != {True, False}:
                return "characterize success and failure"
        elif not deviations:
            return "show the defect or missing capability"
    elif index == 2:
        if (row.get("revision") != first["revision"]
                or not all(text(row.get(k)) for k in ("site", "observed", "cause"))):
            return "missing causal trace on baseline"
    elif index == 3:
        target = runtime.get("target")
        if (row.get("base") != first["revision"] or row.get("site") != records[1]["site"]
                or not text(row.get("revision")) or row["revision"] == first["revision"]
                or not _digest(row.get("artifact")) or row["artifact"] == first["artifact"]
                or not _digest(row.get("diff"))
                or target != {k: row[k] for k in ("revision", "artifact", "diff")}):
            return "patch does not match trace or current build"
    else:
        if row.get("environment") != first["environment"]:
            return "environment changed, reconcile and rebaseline"
        if (row.get("baseline") != first["ref"] or row.get("clean") is not True
                or any(row.get(k) != first[k] for k in ("surface", "kind", "fixture", "preconditions"))
                or any(row.get(k) != records[2][k] for k in ("revision", "artifact"))):
            return "rebuild equivalent clean state on the reviewed artifact"
        cases, regressions = row.get("cases"), row.get("regressions")
        if not _cases(cases) or not _cases(regressions):
            return "missing replay or regression results"
        if ([(c["input"], c["expected"]) for c in cases] !=
                [(c["input"], c["expected"]) for c in first["cases"]]):
            return "changed input, order or expectation"
        if ({c["input"] for c in cases} & {c["input"] for c in regressions}
                or any(c["actual"] != c["expected"] for c in cases + regressions)):
            return "failed replay or missing distinct passing regression"
        if title == "Refactoring":
            resolution = row.get("resolution")
            if (not isinstance(resolution, dict) or resolution.get("removed") is not True
                    or not text(resolution.get("observed"))
                    or resolution["observed"] == records[1]["observed"]):
                return "show that the structural problem is gone"
    return None


def _browser_gap(review, checks):
    matrix = review.get("matrix")
    browser = review.get("browser")
    if (not isinstance(matrix, dict) or not all(map(text, matrix))
            or not all(size in ("narrow", "wide") for size in matrix.values())
            or set(matrix.values()) != {"narrow", "wide"}):
        return "freeze narrow and wide cases"
    if (not isinstance(browser, dict) or browser.get("available") is not True
            or not text(browser.get("engine")) or browser.get("target") != review["target"]):
        return "missing or stale browser run"
    cases = browser.get("cases")
    if not isinstance(cases, dict) or cases.keys() != matrix.keys():
        return "incomplete browser matrix"
    for name, row in cases.items():
        if (not isinstance(row, dict) or row.get("size") != matrix[name]
                or row.get("status") != "PASS" or not _digest(row.get("rendered"))
                or not _digest(row.get("accessibility")) or row["rendered"] == row["accessibility"]):
            return "failed or incomplete browser evidence"
    for owner, kind in (("panda-design", "rendered"), ("panda-test", "accessibility")):
        if (checks[owner].get("engine") != browser["engine"]
                or checks[owner].get("captures") != {name: row[kind] for name, row in cases.items()}):
            return "stale or incomplete " + kind + " review"
    return None


def _stage_gap(row, target):
    """Under ADLC one combined status cannot stand in for its two verdicts."""
    stages = row.get("stages")
    if not isinstance(stages, dict) or set(stages) != {"specification", "quality"}:
        return "record separate specification and quality verdicts"
    for name, stage in stages.items():
        if (not isinstance(stage, dict) or stage.get("target") != target or not text(stage.get("ref"))
                or stage.get("status") != "PASS" or stage.get("disposition") not in ("none", "resolved")):
            return "pending current " + name + " verdict"
    return None


def _quality_gap(review, target, pointer, ui, non_ui_reason, adlc):
    if type(ui) is not bool or (not ui and not reason(non_ui_reason)):
        return "resolve UI impact or explain exclusion"
    if not isinstance(review, dict) or review.get("ui") is not ui:
        return "missing Craft assessment for this impact"
    current = review.get("target")
    if (not isinstance(current, dict) or not text(current.get("revision"))
            or not all(_digest(current.get(k)) for k in ("artifact", "diff"))
            or (target is not None and current != target)):
        return "review differs from current build"
    if not ui and review.get("exclusion") != non_ui_reason:
        return "record the verified non-UI exclusion"
    triggers = review.get("triggers")
    if (not isinstance(triggers, dict) or set(triggers) != {"security", "perf", "skills"}
            or any(type(flag) is not bool for flag in triggers.values())):
        return "resolve all overlapping triggers"
    health, checks = review.get("health"), review.get("checks")
    if (not isinstance(health, dict) or health.get("panda-craft") != "healthy"
            or not isinstance(checks, dict)):
        return "missing Craft or specialist results"

    def passed(owner):
        row = checks.get(owner)
        return (health.get(owner) == "healthy" and isinstance(row, dict)
                and row.get("target") == current and row.get("status") == "PASS"
                and text(row.get("ref")))

    required = ["panda-review"] + ["panda-" + k for k in ("security", "perf") if triggers[k]]
    if ui:
        required.extend(("panda-design", "panda-test"))
    for owner in required:
        if not passed(owner):
            return "pending current " + owner + " evidence"
    if checks["panda-review"]["ref"] != pointer:
        return "review reference changed"
    if adlc and (gap := _stage_gap(checks["panda-review"], current)):
        return gap
    if triggers["skills"] and not any(map(passed, ("panda-skill-lab", "panda-invaris", "panda-evaris"))):
        return "pending behavioral evaluation and baseline comparison"
    return _browser_gap(review, checks) if ui else None


def replay(owner, title, subject, events, *, verified, craft_required, inapplicable=None,
           edit_authorized=False, release_selected=False, publication_authorized=False,
           craft_selected=False, ui=None, non_ui_reason=None, adlc=False):
    """Reconstruct status from ordered events and INDEPENDENT current host checks.

    Pass fresh permission decisions for this scope. Supply verified evidence
    pointers and confirmed exclusions keyed by (subject, title, digest, label).
    For coding lists use (subject, title, digest, "runtime", "records").
    Pin source revision and artifact at selection. Independently check
    the current revision, artifact and diff and supply them as target.
    For explicit Craft supply (subject, title, digest, "craft", "review")
    from current diff classification, installed health and verified results.
    Pin the agreed matrix independently. Rehash rendered and accessibility
    evidence per case from the current browser run before comparing verdicts.
    With adlc=True from a trusted activation, panda-review also needs stages for
    specification and quality, each with target, status, disposition and ref.
    Only supply a pointer after all applicable checks pass on that revision.
    This helper checks records, never the truth of their contents.
    """
    pin = select(owner, title, subject)
    if pin is None:
        if events:
            raise ValueError("unexpected coordination history")
        return None
    labels, outcomes = _history(pin, events)
    binding = (subject, title, pin["sha256"])
    tasks = [{"text": label, "status": "pending"} for label in labels]
    review = LENGTHS[title]
    if "Review impact" in pin["checkpoints"]:
        review = labels.index("Review impact") + 1
    elif title == "Release":
        review = 3

    def pause(index, reason):
        tasks[index - 1].update(status="paused", reason=reason)
        return {"tasks": tasks, "cursor": index}

    for index, task in enumerate(tasks, 1):
        key = (*binding, task["text"])
        event = outcomes[index - 1] if index <= len(outcomes) else {}
        if index == review:
            if type(craft_required) is not bool:
                return pause(index, "resolve Craft requirement")
            if type(adlc) is not bool:
                return pause(index, "resolve ADLC state")
            # Active ADLC requires the Craft gate for changes, whatever craft_required says.
            if craft_required or (adlc and title in CHANGES) or craft_selected is True:
                if craft_selected is not True:
                    return pause(index, "explicit Craft selection required")
                target = verified[(*binding, "runtime", "records")]["target"] if title in CODING else None
                gap = _quality_gap(verified.get((*binding, "craft", "review")), target,
                                   verified.get(key), ui, non_ui_reason, adlc)
                if gap:
                    return pause(index, gap)
        if title == "Release" and index == 3:
            if release_selected is not True or publication_authorized is not True:
                return pause(index, "explicit Release selection and publication authority required")
        if "skip" in event:
            optional = (title == "Documentation" and index == 3) or index > LENGTHS[title]
            if not optional or (inapplicable or {}).get(key) != event["skip"]:
                return pause(index, "mandatory or unsupported skip")
            task.update(status="skipped", reason="skip: " + event["skip"])
            continue
        if title in CHANGES and index == 3 and edit_authorized is not True:
            return pause(index, "edit authority required")
        if not event:
            return {"tasks": tasks, "cursor": index}
        proof = event["evidence"]
        if not text(proof) or verified.get(key) != proof:
            return pause(index, "missing or stale proof")
        if title in CODING and index <= 4:
            gap = _runtime_gap(title, subject, verified.get((*binding, "runtime", "records")), index, proof)
            if gap:
                return pause(index, gap)
        task.update(status="verified", evidence=proof)
    return {"tasks": tasks, "cursor": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Print an initial checklist without starting work.")
    parser.add_argument("title", choices=LENGTHS)
    parser.add_argument("subject", help="task@revision")
    args = parser.parse_args()
    print(markdown(select("panda-lead", args.title, args.subject)))
