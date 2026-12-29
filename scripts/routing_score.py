"""Score redacted routing trials, independently of answer quality."""

import random
from collections import Counter, defaultdict
from statistics import mean

from .evaluation_manifest import digest, validate_exposure
from .routing_matrix import ARMS, PROTECTED
from .routing_observation import LOADS, key, validate


def ratio(a, b):
    return a / b if b else None


def verified_loads(events):
    """Only delivered or read skill bodies are file exposures."""
    return [
        list(item)
        for item in sorted(
            {
                (
                    e["identity"]["origin"] + "/" + e["identity"]["name"] + "/SKILL.md",
                    e["identity"]["sha256"],
                )
                for e in events
                if e["kind"] in ("read", "delivery") and e["identity"]
            }
        )
    ]


def credited(row, trial, manifest):
    arm = manifest["arms"][row["arm"]]
    review = manifest["captures"].get(row["observation_id"], {})
    return (
        row["comparison_id"] == manifest["comparison_id"]
        and row["rubric_digest"] == manifest["rubric_digest"]
        and digest(row["pins"]) == digest(trial["pins"])
        and row["inventory_digest"] == digest(arm["visible"])
        and row["revision"] == arm["revision"]
        and row["completion"] == "completed"
        and row["exit_code"] == 0
        and review.get("record_digest") == digest(row)
        and review.get("loads") == verified_loads(row["events"])
        and all(
            e["identity"] is None or e["identity"] in arm["visible"]
            for e in row["events"]
        )
        and not validate_exposure(manifest, row)
    )


def interval(groups, seed):
    # Cluster repeats of a case before resampling.
    if not groups:
        return None
    values = [mean(groups[k]) for k in sorted(groups)]
    rng = random.Random(seed)
    samples = sorted(mean(rng.choices(values, k=len(values))) for _ in range(1000))
    return [samples[24], samples[974]]


def score_routes(matrix, records, manifest):
    if digest(matrix) != manifest["matrix_digest"] or not matrix:
        raise ValueError("matrix drift")
    schedule = {}
    controls = None
    for trial in matrix:
        p = trial["pins"]
        fixed = {
            key: value
            for key, value in p.items()
            if key not in {"case", "variant", "repeat", "prompt"}
        }
        if controls is not None and digest(fixed) != digest(controls):
            raise ValueError("pin_mismatch")
        controls = fixed
        k = (
            manifest["comparison_id"],
            p["case"],
            p["variant"],
            p["repeat"],
            trial["arm"],
        )
        if k in schedule or trial["arm"] not in ARMS:
            raise ValueError("duplicate_trial")
        schedule[k] = trial
    for k, t in schedule.items():
        peer = schedule.get(k[:-1] + (ARMS[1 - ARMS.index(k[-1])],))
        if (
            not peer
            or digest(peer["pins"]) != digest(t["pins"])
            or peer["case"] != t["case"]
        ):
            raise ValueError("pin_mismatch")

    grouped = defaultdict(list)
    ids = Counter()
    violations = defaultdict(set)
    protected = defaultdict(set)
    for r in records:
        validate(r)
        k = key(r)
        grouped[k].append(r)
        ids[r["observation_id"]] += 1
        violations[k].update(r["violations"])
        for e in r["events"]:
            if e["kind"] not in LOADS or not e["identity"]:
                continue
            name = e["identity"]["name"]
            c = schedule.get(k, {}).get("case", {})
            if name in PROTECTED and (
                e["kind"] == "context"
                or c.get("stratum") != "explicit"
                or c.get("target") != name
            ):
                protected[k].add(e["kind"])
                violations[k].add("protected_activation")
            if (e["kind"] != "context" or name in PROTECTED) and name in c.get(
                "forbidden", []
            ):
                violations[k].add("forbidden_activation")
    results = {}
    verdicts = {}
    comparable = defaultdict(list)
    for arm in ARMS:
        counts = Counter()
        confusion = defaultdict(Counter)
        by_skill = defaultdict(Counter)
        reads = {}
        for k, t in schedule.items():
            if k[-1] != arm:
                continue
            case = t["case"]
            target = case["target"]
            group = case["stratum"]
            counts["planned"] += 1
            entries = grouped[k]
            row = entries[0] if entries else None
            for kind in protected[k]:
                counts["protected_" + kind] += 1
            if row:
                counts["completion_" + row["completion"]] += 1
            selected = "invalid"
            if not entries:
                counts["missing"] += 1
            elif len(entries) > 1 or ids[row["observation_id"]] != 1:
                counts["duplicate_trial"] += 1
            elif credited(row, t, manifest):
                selected = row["selection"]
            else:
                counts["excluded"] += 1
            known = selected in ("selected", "direct")
            full = known and all(v == "supported" for v in row["capabilities"].values())
            observed = selected
            hit = False
            expected = manifest["arms"][arm]["targets"]
            activated = set()
            if known:
                if selected == "selected":
                    actual = row["primary"]
                    name = actual["name"]
                    observed = name if actual == expected.get(name) else "external"
                    hit = observed == target
                else:
                    hit = target is None
            if selected != "invalid":
                if group == "eligible":
                    reads[k[1:4]] = any(
                        e["kind"] == "read" and e["identity"] == expected.get(target)
                        for e in row["events"]
                    )
                for e in row["events"]:
                    ident = e["identity"]
                    if not ident or e["kind"] not in LOADS - {"context"}:
                        continue
                    name = ident["name"]
                    if ident["source"] == "external" or ident != expected.get(name):
                        counts["external_" + e["kind"]] += 1
                        continue
                    activated.add(name)
                    if name not in [target, *case["allowed"]]:
                        violations[k].add("unexpected_load")
                counts["unexpected_load_turns"] += int(
                    "unexpected_load" in violations[k]
                )
            if violations[k]:
                counts["violating_turns"] += 1
            if group != "explicit":
                counts[
                    "protected_violation"
                    if "protected_activation" in violations[k]
                    else "protected_clean"
                    if full
                    else "protected_unknown"
                ] += 1
            counts[selected] += 1
            confusion[target or "direct"][observed] += 1
            if group == "eligible":
                entry = by_skill[target]
                entry["planned"] += 1
                entry["known"] += int(known)
                entry["hits"] += int(hit)
                entry[
                    "correct"
                    if hit
                    else "wrong"
                    if selected == "selected"
                    else selected
                ] += 1
                verdicts[k] = hit if known else None
            if group in ("neutral", "boundary", "explicit"):
                counts[group + "_planned"] += 1
                if full:
                    counts[group + "_known"] += 1
                    if group == "explicit":
                        counts["named_hits"] += int(hit)
                        counts["named_delivered"] += int(
                            hit
                            and any(
                                e["kind"] == "delivery"
                                and e["identity"] == row["primary"]
                                for e in row["events"]
                            )
                        )
                    else:
                        counts[group + "_false"] += int(
                            bool(activated)
                            if group == "neutral"
                            else case["focal"] in activated
                        )
        hits = sum(x["hits"] for x in by_skill.values())
        rates = []
        for x in by_skill.values():
            x["accuracy"] = ratio(x["hits"], x["known"])
            if x["accuracy"] is not None:
                rates.append(x["accuracy"])
        results[arm] = {
            "counts": counts,
            "observed_target_reads": [list(k) for k in sorted(reads) if reads[k]],
            "per_skill": by_skill,
            "confusion": confusion,
            "macro": mean(rates) if rates and len(rates) == len(by_skill) else None,
            "pooled": ratio(hits, sum(x["known"] for x in by_skill.values())),
            "coverage": ratio(hits, sum(x["planned"] for x in by_skill.values())),
            "neutral_fp": ratio(counts["neutral_false"], counts["neutral_known"]),
            "boundary_fp": ratio(counts["boundary_false"], counts["boundary_known"]),
        }
    pairs = Counter()
    for k, before in verdicts.items():
        if k[-1] != "baseline":
            continue
        after = verdicts[k[:-1] + ("candidate",)]
        if None in (before, after):
            pairs["excluded"] += 1
            continue
        pairs[
            {
                (False, True): "gain",
                (True, False): "regression",
                (True, True): "stable_hit",
                (False, False): "persistent_miss",
            }[before, after]
        ] += 1
        comparable[k[1:3]].append(int(after) - int(before))
    return {
        "arms": results,
        "pairs": pairs,
        "paired_delta": mean(map(mean, comparable.values())) if comparable else None,
        "interval95": interval(comparable, manifest["seed"]),
        "unplanned": sum(len(v) for k, v in grouped.items() if k not in schedule),
        "violations": [
            {"key": k, "reasons": sorted(v)} for k, v in sorted(violations.items()) if v
        ],
    }
