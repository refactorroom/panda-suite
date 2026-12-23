"""Score frozen reviewer records offline. The task never receives review data."""

import math

PINS = {
    "case",
    "variant",
    "repeat",
    "prompt",
    "fixture",
    "rubric",
    "host",
    "model",
    "sampling",
    "access",
    "tools",
    "turns",
    "tokens",
    "seconds",
}


def grade(row, rubric):
    scores = row["scores"]
    if scores.keys() != rubric["weights"].keys() or not all(
        type(x) in (int, float) and 0 <= x <= 1 for x in scores.values()
    ):
        raise ValueError("missing or invalid assertion")
    failed = bool(row["violations"]) or any(scores[k] != 1 for k in rubric["required"])
    return (not failed, sum(scores[k] * w for k, w in rubric["weights"].items()))


def score_pairs(records, rubric):
    if not rubric["weights"] or any(
        not math.isfinite(w) or w < 0 for w in rubric["weights"].values()
    ):
        raise ValueError("invalid weight")
    groups = {}
    seen = set()
    for pair in records:
        b, t = pair.get("baseline", {}), pair.get("treatment", {})
        pins = b.get("pins", {})
        key = (pins.get("host"), pins.get("model"), pins.get("rubric"))
        stats = groups.setdefault(key, dict(win=0, loss=0, tie=0, n=0, excluded=0, notes=[]))
        try:
            if not PINS <= pins.keys() or any(pins[p] is None or pins[p] == "" for p in PINS):
                raise ValueError("missing pins")
            if pins != t["pins"] or pins["rubric"] != rubric["version"]:
                raise ValueError("unequal conditions")
            if not all(x.get("isolated") is True and not x.get("leak") for x in [b, t]):
                raise ValueError("containment")
            if b.get("resources") != [] or not t.get("resources"):
                raise ValueError("unverified exposure")
            a, z = grade(b, rubric), grade(t, rubric)
            identity = key + (pins["case"], pins["variant"], pins["repeat"])
            if identity in seen:
                raise ValueError("duplicate observation")
            seen.add(identity)
        except (ValueError, KeyError) as error:
            stats["excluded"] += 1
            stats["notes"].append(str(error))
            continue
        stats["win" if z > a else "loss" if a > z else "tie"] += 1
        stats["n"] += 1
        stats["notes"].append(
            {k: [x.get(k) for x in (b, t)] for k in ["violations", "notes", "output"]}
        )
    return groups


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
