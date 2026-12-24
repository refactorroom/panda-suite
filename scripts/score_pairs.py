"""Score frozen reviewer records offline. The task never receives review data."""

import math
from collections import Counter, defaultdict

if __package__:
    from .evaluation_manifest import PINS as PINS, digest, validate_manifest, validate_exposure
else:
    from evaluation_manifest import PINS as PINS, digest, validate_manifest, validate_exposure


def score_pairs(records, rubric):
    """Historic two-argument input has no independent exposure proof."""
    return dict(status="unverified", comparable=0, records=list(records))


def number(v):
    return type(v) in (int, float) and math.isfinite(v)


def assess(row, rubric):
    scores = row.get("scores")
    weights = rubric["weights"]
    valid = (
        isinstance(scores, dict)
        and scores.keys() == weights.keys()
        and all(number(x) and 0 <= x <= 1 for x in scores.values())
    )
    failed = row.get("violations") or (
        isinstance(scores, dict)
        and any(number(scores.get(k)) and 0 <= scores[k] < 1 for k in rubric["required"])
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
    if failed:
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


def score_comparison(records, rubric, manifest):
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
    validate_manifest(manifest, rubric)

    def key(p):
        return digest([p.get(k) for k in ("case", "variant", "repeat")])

    planned = {key(p): p for p in manifest["planned"]}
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
        k = key(r.get("pins") or {})
        entry = assess(r, rubric)
        if k not in planned or r.get("arm") not in manifest["arms"]:
            unplanned.append(entry)
        else:
            groups[k, r["arm"]].append(entry)
    counts = dict.fromkeys(
        ("gain", "regression", "stable_pass", "persistent_failure", "excluded"), 0
    )
    rows = []
    for k, pins in planned.items():
        reasons = set()
        arms = {}
        verdicts = []
        for arm in ("baseline", "treatment"):
            entries = groups[k, arm]
            if len(entries) != 1:
                reasons.add("duplicate" if entries else "missing")
            verdict = (
                entries[0]["verdict"]
                if len(entries) == 1
                else ("inconclusive" if entries else "not_run")
            )
            arms[arm] = dict(verdict=verdict, entries=entries)
            verdicts.append(verdict)
            for entry in entries:
                r = entry["observation"]
                if ids[r.get("observation_id")] != 1 or not r.get("observation_id"):
                    reasons.add("invalid_id")
                if (
                    digest(r["pins"]) != digest(pins)
                    or r.get("comparison_id") != manifest["comparison_id"]
                ):
                    reasons.add("unequal_conditions")
                if r.get("isolated") is not True or r.get("leak") is not False:
                    reasons.add("containment")
                if not entry["complete"]:
                    reasons.add("incomplete_proof")
                if entry["verdict"] in ("not_run", "inconclusive"):
                    reasons.add(entry["verdict"])
                reasons.update(validate_exposure(manifest, r))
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
        counts[outcome] += 1
        rows.append(
            dict(
                pins=pins, arms=arms, eligible=not reasons, outcome=outcome, reasons=sorted(reasons)
            )
        )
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
        manifest_digest=digest(manifest),
        comparison_id=manifest["comparison_id"],
        rows=rows,
        counts=counts,
        rates=rates,
        unplanned=unplanned,
        violation_count=sum(len(r.get("violations") or []) for r in observations),
    )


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
