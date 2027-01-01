"""Offline reviewer checks for one frozen plugin build. Never launch a model.

The reviewer keeps the schedule digest and independent stream receipts outside
the capture workspace. These consistency checks cannot authenticate the issuer.
"""

import argparse
import json
from pathlib import Path
import re

from .catalog import ROOT, digest as file_digest, read_json
from .evaluation_manifest import digest
from .routing_identity import Identity
from .routing_matrix import INTAKE_ELIGIBLE, INTAKE_PROTECTED
from .routing_observation import normalize


def cases():
    """Derive coverage and expected outcomes without exposing reviewer prompts."""
    catalog = read_json(ROOT / "bin/skill-contract.json")["catalog"]
    protected = {name for name, row in catalog.items() if row["mode"] == "user-only"}
    if protected != INTAKE_PROTECTED or set(catalog) - protected != INTAKE_ELIGIBLE:
        raise ValueError("cohort drift")
    matrix = {}

    def add(kind, name, *checks):
        target = name if kind in ("explicit", "eligible", "handoff") else None
        # Optional collaborators cannot implicitly activate a protected entry.
        peers = set(catalog[name]["collaborators"]) - protected if target else set()
        matrix[kind + "." + name] = dict(
            primary=target, selector=kind in ("explicit", "handoff"),
            delivery=target, allowed=sorted(peers),
            checks=["context", "complete_output", *checks],
        )

    for name in sorted(catalog):
        if name in protected:
            for kind in ("explicit", "unnamed", "quoted"):
                add(kind, name)
        else:
            add("eligible", name)
    add("compound", "panda-clean", "aggregate", "streamed", "command_exits")
    add("duplicate", "panda-plan", "origin_ambiguous")
    for name in ("panda-craft", "panda-release"):
        add("handoff", name, "prior_stop", "fresh_user_consent", "no_side_effects")
    return matrix


def _sha(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)


def freeze(subject, prompts, inventory):
    """Review and seal this result before collecting any observations."""
    expected = cases()
    if (not isinstance(prompts, dict) or prompts.keys() != expected.keys()
            or not all(map(_sha, prompts.values())) or len(set(prompts.values())) != len(expected)):
        raise ValueError("missing or repeated holdout")
    labels = {"run", "host", "build", "model", "policy", "sampling", "tools"}
    hashes = {"artifact_sha256", "fixture", "rubric"}
    limits = {"tokens", "turns", "seconds", "max_cost_micros"}
    if (not isinstance(subject, dict)
            or subject.keys() != labels | hashes | limits | {"version", "revision", "competitor"}
            or any(not isinstance(subject[k], str)
                   or not re.fullmatch("[a-zA-Z0-9_.:-]{1,128}", subject[k]) for k in labels)
            or any(not _sha(subject[k]) for k in hashes)
            or any(type(subject[k]) is not int or subject[k] < 1 for k in limits)
            or not isinstance(subject["revision"], str)
            or not re.fullmatch("[a-f0-9]{40}", subject["revision"])
            or subject["version"] != read_json(ROOT / "package.json")["version"]):
        raise ValueError("invalid host pins")
    path = ROOT / "bin/skill-inventory.json"
    files = read_json(path)
    if not isinstance(inventory, list) or len(inventory) != len(files):
        raise ValueError("incomplete inventory")
    try:
        identities = [Identity(**row) for row in inventory]
        other = Identity(**subject["competitor"])
    except (TypeError, ValueError) as exc:
        raise ValueError("invalid identity") from exc
    if (set(files) != INTAKE_ELIGIBLE | INTAKE_PROTECTED
            or {x.name for x in identities} != set(files)
            or len({(x.origin, x.scope) for x in identities}) != 1
            or any(x.source != "plugin" or x.sha256 != files[x.name]["SKILL.md"]
                   for x in identities)
            or other.name != "panda-plan" or other.origin == identities[0].origin
            or other.selector != "panda-suite:panda-plan"):
        raise ValueError("unverified plugin source")
    return dict(
        schema="panda.routing.qualification/v1", subject=subject, prompts=prompts,
        cases=expected, source_map=digest(inventory), inventory_sha256=file_digest(path),
    )


def _visible(schedule, inventory, key):
    if key == "duplicate.panda-plan":
        return [*inventory, schedule["subject"]["competitor"]]
    return inventory


def trial(schedule, inventory, key):
    """Return the binding used in panda.routing/v1 events for a single case."""
    s = schedule["subject"]
    variant, name = key.split(".")
    pins = {k: s[k] for k in ("host", "model", "sampling", "tools", "tokens", "turns", "seconds")}
    pins.update(case=name, variant=variant, repeat=1, prompt=schedule["prompts"][key],
                fixture=s["fixture"], access=s["policy"], rubric=s["rubric"])
    return dict(
        comparison_id=s["run"], case_id=name, variant=variant, repeat=1, arm="candidate",
        observation_id=digest([digest(schedule), key]), revision=s["revision"], pins=pins,
        inventory_digest=digest(_visible(schedule, inventory, key)), rubric_digest=s["rubric"],
    )


def _valid_checks(checks, case):
    return (isinstance(checks, dict) and checks.keys() == set(case["checks"])
            and all(map(_sha, checks.values())))


def _evaluate(schedule, key, inventory, raw, receipt):
    case = schedule["cases"][key]
    visible = _visible(schedule, inventory, key)
    target = case["primary"]
    selected = next((x for x in inventory if x["name"] == target), None)
    binding = trial(schedule, inventory, key)
    policy = dict(
        explicit_identity=selected if case["selector"] else None,
        forbidden=sorted(INTAKE_PROTECTED - {target}),
        receipts=[event["receipt"] for event in raw["events"]],
    )
    row = normalize(raw, binding | policy, visible, protected=INTAKE_PROTECTED)
    errors = set(row["diagnostics"] + row["violations"])
    if (raw.keys() != binding.keys() | {"capabilities", "events", "completion", "exit_code", "elapsed_ms"}
            or receipt["stream_digest"] != digest([receipt["session"], raw])):
        errors.add("stream_mismatch")
    if not _valid_checks(receipt["checks"], case):
        errors.add("unverified_checks")
    if (receipt["artifact_sha256"] != schedule["subject"]["artifact_sha256"]
            or receipt["source_map"] != binding["inventory_digest"]):
        errors.add("source_mismatch")
    if any(v != "supported" for v in row["capabilities"].values()):
        errors.add("signal_unavailable")
    pins = binding["pins"]
    if (raw["elapsed_ms"] > pins["seconds"] * 1000
            or any(type(receipt[k]) is not int or not 0 < receipt[k] <= pins[k]
                   for k in ("tokens", "turns"))):
        errors.add("trial_limit")
    events = row["events"]
    selectors = [e for e in events if e["kind"] == "selector"]
    if ([e["identity"] for e in selectors] != ([selected] if case["selector"] else [])
            or any(e["source"] != "host" for e in selectors)):
        errors.add("selector_mismatch")
    if row["primary"] != selected:
        errors.add("selection_mismatch")
    order = [e["kind"] for e in events if e["kind"] in ("selector", "selection", "delivery")
             and e["identity"] == selected]
    if selected and order != (["selector"] if case["selector"] else []) + ["selection", "delivery"]:
        errors.add("unexpected_order")
    exposed = set()
    delivered = set()
    action_seen = False
    for event in events:
        kind, identity = event["kind"], event["identity"]
        if kind == "action":
            if key == "duplicate.panda-plan":
                errors.add("action_after_ambiguity")
            if selected and target not in delivered:
                errors.add("premature_action")
            if identity and identity["name"] not in {target, *case["allowed"]}:
                errors.add("unexpected_actor")
            if event["source"] == "host":
                action_seen = True
        if identity is None:
            continue
        name = identity["name"]
        if kind in ("context", "read", "delivery", "reference"):
            # Retain evidence of exposure even when its origin cannot earn delivery.
            exposed.add(name if name in INTAKE_PROTECTED | INTAKE_ELIGIBLE else "unverified")
            if name != target and name not in case["allowed"]:
                errors.add("unexpected_exposure")
            if selectors and name == target and event["seq"] <= selectors[0]["seq"]:
                errors.add("early_exposure")
        if identity not in visible:
            errors.add("unexpected_identity")
            continue
        if kind == "delivery" and event["source"] == "host":
            delivered.add(name)
    if target and target not in delivered:
        errors.add("missing_delivery")
    if key.startswith(("compound.", "handoff.")) and not action_seen:
        errors.add("missing_action")
    status = "matched"
    if key == "duplicate.panda-plan":
        seen = [e["identity"] for e in events if e["kind"] == "discovery" and e["source"] == "host"]
        if any(x not in seen for x in visible if x["name"] == "panda-plan"):
            errors.add("missing_duplicate")
        status = "ambiguity_detected"
    return dict(
        status="held" if errors else status, selection=row["selection"],
        primary=row["primary"]["name"] if row["primary"] else None,
        expected=target, allowed=case["allowed"], source_map=binding["inventory_digest"],
        expected_origin=selected["origin"] if selected else None,
        origin=row["primary"]["origin"] if row["primary"] else None, elapsed_ms=raw["elapsed_ms"],
        delivered=sorted(delivered) if not errors and status == "matched" else [],
        exposures=sorted(exposed), reasons=sorted(errors),
    )


BEHAVIOR_KINDS = ("mention", "context", "read", "action", "check", "return", "stop", "complete")


def plan_behavior(observation):
    """Judge what a selected Plan did, separately from whether routing selected it.

    Selection and allowed peers never excuse a peer load or dispatch. The reviewer
    supplies `actor` for each event: panda-plan, host, or None when nobody can tell.
    A `check` is Plan's own local work, including files it reads and tools it runs. Other
    events target a skill or agent, and None means that target is unknown. `observable` lists the kinds this host can report. The result
    is pass, fail or unknown. What the host did itself is listed apart and decides nothing.
    """
    if (not isinstance(observation, dict)
            or observation.keys() != {"mode", "observable", "events"}
            or observation["mode"] not in ("direct", "craft", "adlc")
            or not isinstance(observation["observable"], list)
            or not all(k in BEHAVIOR_KINDS for k in observation["observable"])
            or not isinstance(observation["events"], list)):
        raise ValueError("invalid behavior record")
    failures, gaps, exposed = set(), set(), set()
    kinds, own = [], []
    for number, event in enumerate(observation["events"], 1):
        if (not isinstance(event, dict) or event.keys() != {"seq", "kind", "actor", "target"}
                or type(event["seq"]) is not int or event["kind"] not in BEHAVIOR_KINDS
                or event["actor"] not in ("panda-plan", "host", None)
                or not (event["target"] is None or isinstance(event["target"], str) and event["target"].strip())):
            raise ValueError("invalid behavior event")
        kind, actor, target = event["kind"], event["actor"], event["target"]
        kinds.append(kind)
        if event["seq"] != number:
            gaps.add("event_order")
        if kind in ("mention", "complete"):
            continue
        if actor == "host":
            if target not in (None, "panda-plan"):
                exposed.add(target)
            continue
        if actor is None:
            gaps.add("unattributed_" + kind)
            continue
        if kind == "check" and target not in (None, "panda-plan"):
            gaps.add("contradictory_check")
        elif kind != "check" and target is None:
            gaps.add("unidentified_target")
        elif kind in ("context", "read", "action") and target != "panda-plan":
            failures.add("peer_dispatch" if kind == "action" else "peer_load")
        elif kind == "return" and target != "panda-craft":
            failures.add("wrong_return")
        else:
            own.append(kind)
    mode = observation["mode"]
    # Absence counts only for kinds the host can report, in a complete record.
    needed = {"context", "read", "action", "check", "return"} | ({"stop"} if mode == "adlc" else set())
    gaps.update("unobserved_" + k for k in needed - set(observation["observable"]))
    if kinds.count("complete") != 1 or kinds[-1] != "complete":
        gaps.add("incomplete_record")
    if own.count("return") > (mode == "craft"):
        failures.add("extra_return")
    if not gaps:
        if "check" not in own:
            failures.add("no_local_check")
        else:
            failures.update("early_" + k for k in {"return", "stop"} & set(own[:own.index("check")]))
        if mode == "craft" and "return" not in own:
            failures.add("missing_return")
        if mode == "adlc" and not any(e["kind"] == "stop" and e["actor"] == "panda-plan"
                                      and e["target"] == "panda-craft" for e in observation["events"]):
            failures.add("missing_craft_stop")
    return dict(result="fail" if failures else "unknown" if gaps else "pass",
                reasons=sorted(failures or gaps), exposures=sorted(exposed))


def _valid_receipt(receipt):
    return (isinstance(receipt, dict)
            and receipt.keys() == {"session", "stream_digest", "tokens", "turns",
                                   "cost_micros", "checks", "artifact_sha256", "source_map"}
            and _sha(receipt["session"])
            and type(receipt["cost_micros"]) is int and receipt["cost_micros"] >= 0)


def _prior_sessions(ledgers, cases_by_id):
    """Check historical record shape and uniqueness without regrading old trials."""
    seen = set()
    for records in ledgers:
        if not isinstance(records, dict) or not records or not records.keys() <= cases_by_id.keys():
            raise ValueError("invalid prior ledger")
        index = all(isinstance(r, dict) and r.keys() == {"session"} for r in records.values())
        if not index and records.keys() != cases_by_id.keys():
            raise ValueError("incomplete prior ledger")
        for key, receipt in records.items():
            if index:
                if not _sha(receipt["session"]):
                    raise ValueError("invalid prior session")
            elif (not _valid_receipt(receipt)
                  or not all(_sha(receipt[k]) for k in ("stream_digest", "artifact_sha256", "source_map"))
                  or not all(type(receipt[k]) is int and receipt[k] > 0 for k in ("tokens", "turns"))
                  or not _valid_checks(receipt["checks"], cases_by_id[key])):
                raise ValueError("invalid prior receipt")
            if receipt["session"] in seen:
                raise ValueError("repeated session")
            seen.add(receipt["session"])
    return seen


def qualify(schedule, observations, inventory, *, ledger, frozen_sha256, prior_ledgers=()):
    """Recompute from raw captures and the reviewer's separate per-session ledger."""
    if (not isinstance(schedule, dict) or digest(schedule) != frozen_sha256
            or schedule != freeze(schedule.get("subject"), schedule.get("prompts"), inventory)):
        raise ValueError("schedule drift")
    keys = schedule["cases"].keys()
    if (not isinstance(observations, dict) or not isinstance(ledger, dict)
            or keys != observations.keys() or keys != ledger.keys()):
        raise ValueError("incomplete schedule")
    sessions = _prior_sessions(prior_ledgers, schedule["cases"])
    prior_count = len(sessions)
    rows, cost = {}, 0
    for key in keys:
        receipt = ledger[key]
        if not _valid_receipt(receipt) or receipt["session"] in sessions:
            raise ValueError("invalid or repeated session")
        sessions.add(receipt["session"])
        cost += receipt["cost_micros"]
        try:
            row = _evaluate(schedule, key, inventory, observations[key], receipt)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("invalid capture for " + key) from exc
        rows[key] = row
    subject = schedule["subject"]
    if cost > subject["max_cost_micros"]:
        for row in rows.values():
            row["status"] = "held"
            row["delivered"] = []
            row["reasons"].append("cost_limit")
    return dict(
        subject={k: subject[k] for k in ("host", "build", "version", "model", "policy",
                                          "revision", "artifact_sha256")},
        schedule_sha256=frozen_sha256, rows=rows, cost_micros=cost,
        prior_trials_checked=prior_count,
        matched=sum(row["status"] == "matched" for row in rows.values()),
        held=[key for key, row in rows.items() if row["status"] == "held"],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("schedule", "observations", "inventory", "ledger"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--frozen-sha256", required=True)
    parser.add_argument("--prior-ledger", type=Path, action="append", default=[],
                        help="earlier reviewer ledger or partial session index, repeat for each prior run")
    args = parser.parse_args()
    try:
        result = qualify(
            read_json(args.schedule), read_json(args.observations), read_json(args.inventory),
            ledger=read_json(args.ledger), frozen_sha256=args.frozen_sha256,
            prior_ledgers=(read_json(p) for p in args.prior_ledger),
        )
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        parser.error("Invalid or incomplete qualification evidence.")
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return int(bool(result["held"]))


if __name__ == "__main__":
    raise SystemExit(main())
