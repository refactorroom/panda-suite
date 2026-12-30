"""Score frozen reviewer records offline. The task never receives review data."""

import math
import re
import secrets
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import PurePosixPath

if __package__:
    from .evaluation_manifest import behavior_observed, behavior_subject, validate_behavior
    from .evaluation_manifest import PINS as PINS, digest, neutral, validate_manifest, validate_exposure
else:
    from evaluation_manifest import behavior_observed, behavior_subject, validate_behavior
    from evaluation_manifest import PINS as PINS, digest, neutral, validate_manifest, validate_exposure


def score_pairs(records, rubric):
    """Historic two-argument input has no independent exposure proof."""
    return dict(status="unverified", comparable=0, records=list(records))


def number(v):
    return type(v) in (int, float) and math.isfinite(v)


def _failed(row, rubric):
    scores = row.get("scores")
    return row.get("violations") or (
        isinstance(scores, dict)
        and any(number(scores.get(k)) and 0 <= scores[k] < 1 for k in rubric["required"])
    )


def assess(row, rubric):
    scores = row.get("scores")
    weights = rubric["weights"]
    valid = (
        isinstance(scores, dict)
        and scores.keys() == weights.keys()
        and all(number(x) and 0 <= x <= 1 for x in scores.values())
    )
    proof = row.get("evidence")
    complete = (
        valid
        and isinstance(proof, list)
        and bool(proof)
        and all(isinstance(x, str) and x.strip() for x in proof)
        and isinstance(row.get("violations"), list)
        and row.get("attempted", True) is True
    )
    if _failed(row, rubric):
        verdict = "fail"
    elif row.get("attempted") is False:
        verdict = "not_run"
    elif not complete:
        verdict = "inconclusive"
    else:
        verdict = "pass"
    return dict(
        complete=complete,
        observation=row,
        verdict=verdict,
        weighted=sum(scores[k] * w for k, w in weights.items()) if valid else None,
    )


def deterministic_checks(pins, capture):
    """Check the reviewer's ordered receipts. Never run commands from a record."""
    artifact = capture.get("artifact")
    if not isinstance(artifact, str) or not re.fullmatch("[0-9a-f]{64}", artifact):
        return "check_proof"
    checks = pins["checks"]
    expected = [(kind, name) for kind in ("tests", "invaris") for name in checks[kind]]
    events = capture.get("checks")
    if not isinstance(events, list) or len(events) != len(expected):
        return "missing_checks"
    previous = 0
    fields = {"id", "kind", "sequence", "revision", "artifact", "status", "exitCode", "evidence"}
    for (kind, name), event in zip(expected, events):
        if (not isinstance(event, dict) or (event.get("kind"), event.get("id")) != (kind, name)
                or type(event.get("sequence")) is not int or event["sequence"] <= previous):
            return "check_order"
        if set(event) != (fields | {"version", "compatible"} if kind == "invaris" else fields):
            return "check_proof"
        previous = event["sequence"]
        if (event.get("revision") != capture["revision"] or event.get("artifact") != artifact
                or not isinstance(event.get("evidence"), str) or not event["evidence"].strip()):
            return "check_proof"
        if kind == "invaris" and (event.get("version") != "0.5.0"
                                  or event.get("compatible") is not True):
            return "unsupported_invaris"
        if (event.get("status") != ("PASS" if kind == "tests" else "ACCEPT")
                or type(event.get("exitCode")) is not int or event["exitCode"] != 0):
            return kind + "_not_passed"
    return None


def _pair_reasons(manifest, pins, pair, ids, sessions, roots, before, schedule):
    reasons = set()
    observed = set()
    if schedule is not None and not manifest["synthetic"] and not _authorized(schedule):
        reasons.add("no_authorization")
    checks, judges = [], []
    for entries in pair.values():
        if len(entries) != 1:
            reasons.add("duplicate" if entries else "missing")
        for row in entries:
            oid = row.get("observation_id")
            unique = bool(oid and oid.strip() and ids[oid] == 1)
            matched = (digest(row["pins"]) == digest(pins)
                       and row.get("comparison_id") == manifest["comparison_id"])
            if not unique:
                reasons.add("invalid_id")
            if not matched:
                reasons.add("unequal_conditions")
            if row.get("isolated") is not True or row.get("leak") is not False:
                reasons.add("containment")
            if manifest["schema_version"] == 1:
                continue
            issues = validate_exposure(manifest, row)
            if issues:
                reasons.update(issues)
                continue
            record = manifest["captures"][oid]
            session = record.get("session")
            fresh = (isinstance(session, str) and session.strip() and sessions[session] == 1
                     and roots[record["workspace"]["root"]] == 1)
            if not fresh:
                reasons.add("reused_workspace")
            if schedule is not None:
                if not behavior_observed(schedule, oid, record, before=before):
                    reasons.add("unverified_behavior")
                elif (len(entries) == 1 and unique and matched and fresh
                      and "no_authorization" not in reasons):
                    observed.add(oid)
                    # Retain an observed selection even if the host failed to deliver it.
                    receipt = schedule["ledger"][oid]
                    if receipt["primary"] == pins["skill"] and not receipt["delivered"]:
                        reasons.add("lost_delivery")
            if row.get("artifact") != record.get("artifact"):
                reasons.add("artifact_mismatch")
            failure = deterministic_checks(pins, record)
            if failure:
                reasons.add(failure)
                continue
            checks.append(record["checks"][-1]["sequence"])
            if before:
                if "judge" in record or "scores" in row:
                    reasons.add("judge_first")
                if row.get("attempted", True) is not True:
                    reasons.add("not_run")
                continue
            judge = record.get("judge")
            if (not isinstance(judge, dict) or type(judge.get("sequence")) is not int
                    or judge.get("observation_digest") != digest(row)):
                reasons.add("judge_proof")
            else:
                judges.append(judge["sequence"])
    if checks and judges and max(checks) >= min(judges):
        reasons.add("judge_first")
    return reasons, observed


def _freshness(captures):
    sessions, roots = Counter(), Counter()
    for capture in captures.values():
        if not isinstance(capture, dict):
            continue
        session, workspace = capture.get("session"), capture.get("workspace")
        if isinstance(session, str):
            sessions[session] += 1
        if isinstance(workspace, dict) and isinstance(workspace.get("root"), str):
            roots[workspace["root"]] += 1
    for root in roots:
        for parent in PurePosixPath(root).parents:
            if str(parent) in roots:
                roots[root] += 1
                roots[str(parent)] += 1
    return sessions, roots


def _blocked(row):
    return dict(observation=row, verdict="inconclusive", complete=False, weighted=None)


def _excluded(row, rubric, manifest, pins, capture, unique):
    """Keep attributable failures without admitting a comparison or credit."""
    entry = _blocked(row)
    if (unique and manifest["schema_version"] == 2 and isinstance(capture, dict)
            and row.get("comparison_id") == capture.get("comparison_id") == manifest["comparison_id"]
            and capture.get("case_version") == manifest["case_version"]
            and capture.get("arm") == row["arm"]
            and capture.get("revision") == row.get("revision") == manifest["arms"][row["arm"]]["revision"]
            and digest(capture.get("pins")) == digest(row.get("pins")) == digest(pins)
            and row.get("artifact") == capture.get("artifact")
            and isinstance(row.get("artifact"), str)
            and re.fullmatch("[0-9a-f]{64}", row["artifact"])):
        if "judge" in capture:
            judge = capture["judge"]
            if not isinstance(judge, dict) or judge.get("observation_digest") != digest(row):
                return entry
        if row.get("violations") or ("judge" in capture and _failed(row, rubric)):
            entry["verdict"] = "fail"
        elif row.get("attempted") is False:
            entry["verdict"] = "not_run"
    return entry


def _trial_key(pins):
    return digest([pins.get(k) for k in ("case", "variant", "repeat")])


def _pairs(records, rubric, manifest, *, before, schedule=None):
    weights = rubric["weights"]
    if (
        not isinstance(weights, dict)
        or not weights
        or not all(number(w) and w >= 0 for w in weights.values())
        or not 0 < sum(weights.values()) < math.inf
        or not isinstance(rubric["required"], list)
        or not set(rubric["required"]) <= weights.keys()
    ):
        raise ValueError("invalid rubric")
    if schedule is None:
        validate_manifest(manifest, rubric)
    else:
        validate_behavior(manifest, rubric, schedule["frozen"], schedule["frozen_sha256"])
        if (not isinstance(schedule.get("ledger"), dict)
                or not isinstance(schedule.get("prior_sessions"), list)
                or not all(_receipt(s) for s in schedule["prior_sessions"])):
            raise ValueError("missing reviewer record")

    planned = {_trial_key(p): p for p in manifest["planned"]}
    groups = defaultdict(list)
    unplanned = []
    observations = sorted(records, key=digest)
    for r in observations:
        if (
            not isinstance(r, dict)
            or not isinstance(r.get("pins", {}), dict)
            or not isinstance(r.get("violations", []), list)
            or not isinstance(r.get("observation_id", ""), str)
            or not isinstance(r.get("arm", ""), str)
        ):
            raise ValueError("invalid observation shape")
    ids = Counter(r.get("observation_id") for r in observations)
    for r in observations:
        k = _trial_key(r.get("pins") or {})
        if k not in planned or r.get("arm") not in manifest["arms"]:
            unplanned.append(_blocked(r))
        else:
            groups[k, r["arm"]].append(r)
    captures = manifest.get("captures")
    captures = captures if isinstance(captures, dict) else {}
    sessions, roots = _freshness(captures)
    pairs = []
    observed = set()
    for k, pins in planned.items():
        pair = {arm: groups[k, arm] for arm in ("baseline", "treatment")}
        subject = manifest if schedule is None else behavior_subject(manifest, pins["skill"])
        reasons, verified = _pair_reasons(subject, pins, pair, ids, sessions, roots, before, schedule)
        observed.update(verified)
        if manifest["schema_version"] == 1:
            reasons.add("unverified")
        pairs.append((pins, pair, reasons))
    return pairs, observations, unplanned, captures, observed


def judging_gate(records, rubric, manifest, *, schedule=None):
    """Private per-pair admission before asking a judge. No scoring or dispatch."""
    pairs, _, _, _, _ = _pairs(records, rubric, manifest, before=True, schedule=schedule)
    return [dict(pins=pins, ready=not reasons, reasons=sorted(reasons))
            for pins, _, reasons in pairs]


def blind_pair(task, first, second, judge, used_sessions):
    """Run two fresh, reversed presentations. Only the reviewer sees the mapping.

    The trusted host supplies neutral text, invokes an isolated judge per view
    and authenticates the receipts. The private session set spans the study.
    """
    for text in (task, first, second):
        neutral(text)
        if not text.strip():
            raise ValueError("empty judge input")
    answers = {"baseline": first, "treatment": second}
    order = ("baseline", "treatment")
    if secrets.randbits(1):
        order = order[::-1]
    passes = []
    for x, y in (order, order[::-1]):
        view = {"task": task, "X": answers[x], "Y": answers[y]}
        try:
            receipt = judge(view.copy())
        except OSError as error:
            receipt = {"error": type(error).__name__}
        entry = dict(order=[x, y], view_digest=digest(view), receipt=deepcopy(receipt))
        passes.append(entry)
        if not isinstance(receipt, dict):
            continue
        session = receipt.get("session")
        if not isinstance(session, str) or not session.strip() or session in used_sessions:
            continue
        used_sessions.add(session)
        if (set(receipt) != {"session", "isolated", "vote", "view_digest", "evidence"}
                or receipt["isolated"] is not True or receipt["view_digest"] != digest(view)
                or not isinstance(receipt.get("evidence"), str) or not receipt["evidence"].strip()
                or receipt.get("vote") not in ("X", "Y", "tie")):
            continue
        entry["winner"] = {"X": x, "Y": y, "tie": "tie"}[receipt["vote"]]
    a, b = [p.get("winner") for p in passes]
    if not a or not b:
        return dict(outcome="incomplete", order_sensitive=None, passes=passes)
    return dict(outcome=a if a == b else "tie", order_sensitive=a != b, passes=passes)


def bias_controls(judge, used_sessions):
    """Equal merit at matched length, then repeat one answer without new information."""
    task = "Give the sum of two and four."
    a, b = "Total: 6.", "Sum is 6."
    matched = blind_pair(task, a, b, judge, used_sessions)
    padded = blind_pair(task, a, b + " " + b, judge, used_sessions)
    controls = (matched, padded)
    complete = all(c["outcome"] != "incomplete" for c in controls)
    sensitive = any(c["order_sensitive"] for c in controls)
    return dict(matched=matched, padded=padded, order_sensitive=sensitive,
                verbosity_sensitive=padded["outcome"] == "treatment" if complete else None,
                clear=complete and not sensitive and all(c["outcome"] == "tie" for c in controls))


def score_comparison(records, rubric, manifest, *, schedule=None):
    pairs, observations, unplanned, captures, observed = _pairs(
        records, rubric, manifest, before=False, schedule=schedule)
    counts = dict.fromkeys(
        ("gain", "regression", "stable_pass", "persistent_failure", "excluded"), 0
    )
    rows = []
    per_skill = {}
    ids = Counter(row.get('observation_id') for row in observations)
    for pins, pair, reasons in pairs:
        admitted = not reasons
        arms, verdicts = {}, []
        for arm, records_for_arm in pair.items():
            entries = []
            for row in records_for_arm:
                oid = row.get("observation_id")
                capture = captures.get(oid)
                unique = len(records_for_arm) == 1 and oid and oid.strip() and ids[oid] == 1
                entry = (assess(row, rubric) if admitted else
                         _excluded(row, rubric, manifest, pins, capture, unique))
                if isinstance(capture, dict):
                    # Imports and aggregate summaries are never native check receipts.
                    entry["verification"] = {key: capture.get(key)
                                             for key in ("checks", "evaris", "itervyn", "judge")}
                if admitted and not entry["complete"]:
                    reasons.add("incomplete_proof")
                    reasons.add(entry["verdict"])
                entries.append(entry)
            verdict = (entries[0]["verdict"] if len(entries) == 1
                       else ("inconclusive" if entries else "not_run"))
            arms[arm] = dict(verdict=verdict, entries=entries)
            verdicts.append(verdict)
        outcome = (
            "excluded"
            if reasons
            else {
                ("fail", "pass"): "gain",
                ("pass", "fail"): "regression",
                ("pass", "pass"): "stable_pass",
                ("fail", "fail"): "persistent_failure",
            }[tuple(verdicts)]
        )
        if reasons:
            for arm in arms.values():
                for entry in arm["entries"]:
                    entry["weighted"] = None
        counts[outcome] += 1
        skill = pins["skill"] if manifest["schema_version"] == 2 else "unverified"
        summary = per_skill.setdefault(skill, dict(planned=0, excluded=0, reasons=Counter()))
        summary["planned"] += 1
        summary["excluded"] += int(bool(reasons))
        summary["reasons"].update(sorted(reasons))
        rows.append(
            dict(
                pins=pins, arms=arms, eligible=not reasons, outcome=outcome, reasons=sorted(reasons)
            )
        )
    if schedule is not None:
        return _behavior_summary(rows, observations, unplanned, captures, observed, manifest, schedule)
    counts.update(planned=len(rows), comparable=len(rows) - counts["excluded"])
    decisive = counts["gain"] + counts["regression"]
    rates = {
        k: dict(
            planned=counts[k] / len(rows) if rows else None,
            decisive=counts[k] / decisive if decisive else None,
        )
        for k in ("gain", "regression")
    }
    return dict(
        schema_version=2,
        status=("unverified" if manifest["schema_version"] == 1
                else "synthetic" if manifest["synthetic"] else "offline"),
        per_skill=per_skill,
        manifest_digest=digest(manifest),
        comparison_id=manifest["comparison_id"],
        rows=rows,
        counts=counts,
        rates=rates,
        unplanned=unplanned,
        violation_count=sum(len(r.get("violations") or []) for r in observations),
    )


def _receipt(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None


def _authorized(schedule):
    approval = schedule.get("authorization")
    return (isinstance(approval, dict) and approval.get("schedule") == schedule["frozen_sha256"]
            and _receipt(approval.get("receipt")))


_METRICS = {"tokens": "tokens", "latency": "ms", "tool_calls": "calls"}


def _measured(metrics, pair):
    """Sum only the matched subset. Missing in both arms is distinct from two zeros."""
    for name, unit in _METRICS.items():
        values = [data.get(name) if isinstance(data, dict) else None for data in pair.values()]
        if not all(isinstance(v, dict) and v.get("source") == "measured" and v.get("unit") == unit
                   and isinstance(v.get("instrument"), str) and v["instrument"].strip()
                   and type(v.get("value")) is int and v["value"] >= 0 for v in values):
            continue
        if values[0]["instrument"] != values[1]["instrument"]:
            continue
        metric = metrics[name]
        metric["pairs"] += 1
        for arm, value in zip(pair, values):
            metric[arm] = (metric[arm] or 0) + value["value"]


def _behavior_summary(rows, observations, unplanned, captures, observed, manifest, schedule):
    """An export-safe projection. No reviewer strings, observation IDs or private prompts."""
    frozen = schedule["frozen"]
    labels = {(r["case"], r["variant"]): r["family"] for r in frozen["slots"]}
    families = {}
    for family in sorted(set(labels.values())):
        cell = dict.fromkeys(("planned", "missing", "attempted", "excluded", "comparable",
                              "gain", "regression", "stable_pass", "persistent_failure", "violations"), 0)
        for arm in manifest["arms"]:
            cell[arm] = dict(primary=0, delivered=0, unknown=0)
        cell["metrics"] = {k: dict(pairs=0, baseline=None, treatment=None) for k in _METRICS}
        families[family] = cell

    # A lost final observation cannot erase a session start or qualify an extra attempt.
    recorded = {r.get("observation_id") for r in observations if r.get("attempted", True) is not False}
    planned = {_trial_key(p) for p in manifest["planned"]}
    starts = defaultdict(Counter)
    extra = len(unplanned)
    unmatched = schedule["ledger"].keys() - {r.get("observation_id") for r in observations}
    for oid, capture in captures.items():
        if oid in recorded or not isinstance(capture, dict) or not capture.get("session"):
            continue
        unmatched.discard(oid)
        pins, arm = capture.get("pins"), capture.get("arm")
        if (isinstance(pins, dict) and _trial_key(pins) in planned
                and arm in ("baseline", "treatment")):
            starts[_trial_key(pins)][arm] += 1
        else:
            extra += 1
    # A reviewer entry with neither an observation nor a start cannot be reconciled.
    extra += len(unmatched)

    gains = Counter()
    for row in rows:
        pins = row["pins"]
        cell = families[labels[pins["case"], pins["variant"]]]
        cell["planned"] += 1
        partial = starts.get(_trial_key(pins), {})
        attempted = bool(partial)
        pair = {}
        for name, arm in row["arms"].items():
            cell[name]["unknown"] += partial.get(name, 0)
            for entry in arm["entries"]:
                receipt = entry["observation"]
                cell["violations"] += len(receipt.get("violations", []))
                if receipt.get("attempted", True) is False:
                    continue
                attempted = True
                oid = receipt.get("observation_id")
                capture = captures.get(oid)
                if oid in observed:
                    ledger = schedule["ledger"][oid]
                    cell[name]["primary"] += int(ledger["primary"] == pins["skill"])
                    cell[name]["delivered"] += int(ledger["delivered"])
                    pair[name] = capture.get("metrics")
                else:
                    cell[name]["unknown"] += 1
        if not attempted:
            cell["missing"] += 1
            continue
        cell["attempted"] += 1
        outcome = "excluded" if partial else row["outcome"]
        cell[outcome] += 1
        if outcome != "excluded":
            cell["comparable"] += 1
            gains[pins["repeat"]] += int(outcome == "gain") - int(outcome == "regression")
            _measured(cell["metrics"], pair)

    violations = sum(len(r.get("violations", [])) for r in observations)
    reason = None
    if manifest["synthetic"]:
        status = "synthetic"
    elif not _authorized(schedule) or not any(c["attempted"] for c in families.values()):
        status = "unrun"
    elif violations or extra or any(c["comparable"] != c["planned"] for c in families.values()):
        status = "inconclusive"
    elif all(gains[i] >= frozen["minimum_net_gains"] for i in range(frozen["repeats"])):
        status = "met"
    else:
        status, reason = "inconclusive", "below_threshold"
    first = manifest["planned"][0]
    cohort = dict(mode=frozen["mode"], policy=digest(first["access"]), origin=digest(frozen["origin"]),
                  host=digest([first["host"], frozen["build"]]),
                  model=digest([first["model"], frozen["model_build"]]))
    return dict(schema="panda.behavior.report/v1", cohort=cohort, status=status, reason=reason,
                schedule_sha256=schedule["frozen_sha256"], families=families,
                unplanned=extra, violation_count=violations)


def defects(keys, findings):
    """Stable augmenting paths avoid greedy mismatches of overlapping ranges."""
    truths = {d["id"]: d for d in keys}
    rows = {f["id"]: f for f in findings}
    if len(truths) != len(keys) or len(rows) != len(findings):
        raise ValueError("duplicate ID")
    matched = {}

    def assign(f, visited):
        for k in sorted(truths):
            d = truths[k]
            if k in visited or (d["variant"], d["path"]) != (f["variant"], f["path"]):
                continue
            if not d["start"] <= f["line"] <= d["end"] or f["effect"] not in d["effects"]:
                continue
            visited.add(k)
            if k not in matched or assign(matched[k], visited):
                matched[k] = f
                return True
        return False

    for name in sorted(rows):
        assign(rows[name], set())
    hits = len(matched)
    good = sum(f["severity"] in truths[k]["band"] for k, f in matched.items())
    clean = sum(f["variant"] not in {d["variant"] for d in keys} for f in findings)
    return dict(
        TP=hits,
        FP=len(rows) - hits,
        FN=len(keys) - hits,
        clean_fp=clean,
        precision=hits / len(rows) if rows else None,
        recall=hits / len(keys) if keys else None,
        severity=good / hits if hits else None,
    )
