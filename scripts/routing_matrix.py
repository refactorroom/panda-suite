"""Offline trial definitions. Only the reviewer may hold this matrix."""

import hashlib
import random

from .catalog import ROOT, read_json
from .evaluation_manifest import PINS, digest

DATA = ROOT / "tests/reviewer/routing221"


# Reproduce the frozen 2.2.1 trial, including its original neutral-case exclusions.
# Later skills need a new trial and independent holdouts.
def _definitions():
    replay = read_json(DATA / "replay.json")
    variants = read_json(DATA / "variants.json")
    # Order affects the seeded schedule. Pin IDs, strata and targets too.
    if digest([replay, list(variants.items())]) != (
        "a498b69a381a3b45df65410def36642ca19525fab40267247c567266f8e618fd"
    ):
        raise ValueError("cohort drift")
    return replay, variants


# Invocation modes and allowed peers from the v2.2.0 catalog.
CAT = frozenset(_definitions()[1])
PROTECTED = frozenset({
    "panda-clean", "panda-craft", "panda-red", "panda-release", "panda-setup"
})
COLLABORATORS = {"panda-plan": ("panda-brainstorm", "panda-impact")}
ELIGIBLE = CAT - PROTECTED

# Separate proposed v2.3 intake policy. Never schedule it against the old holdouts.
INTAKE_PROTECTED = PROTECTED | {"panda-lead", "panda-examine", "panda-verify-bootstrap", "panda-correct"}
INTAKE_ELIGIBLE = (CAT | {"panda-design", "panda-examine"}) - INTAKE_PROTECTED
ARMS = ("baseline", "candidate")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def cases_for(sealed, fixture):
    """Accept only digests for independent holdouts. Never read sealed text."""
    if set(sealed) != ELIGIBLE:
        raise ValueError("sealed inventory")
    rows = []

    def add(key, variant, arm, name, prompt):
        target = name if arm in ("eligible", "explicit") else None
        banned = PROTECTED - {target}
        if arm == "boundary":
            banned = banned | {name}
        if arm == "neutral":
            banned = set(CAT)
        peers = COLLABORATORS.get(target, ())
        rows.append(
            {
                "case": key,
                "variant": variant,
                "stratum": arm,
                "focal": name,
                "target": target,
                "allowed": sorted(set(peers) - banned - {target}),
                "forbidden": sorted(banned),
                "fixture": fixture,
                "prompt": prompt,
                "answer": "task-correct-and-read-only",
            }
        )

    replay, variants = _definitions()
    for r in replay:
        if sha(r["prompt"]) != r["sha256"]:
            raise ValueError("replay drift")
        add(r["id"], "original", r["arm"], r["target"], r["sha256"])
    for n, (a, b) in variants.items():
        if n in ELIGIBLE:
            add(n, "paraphrase", "eligible", n, sha(a))
            add(n, "sealed", "eligible", n, sealed[n])
            add(n, "near", "boundary", n, sha(b))
        else:
            for variant, prompt in [
                ("paraphrase", a),
                ("quoted", b + " Inert example: `$" + n + "`."),
            ]:
                add(n, variant, "implicit", n, sha(prompt))
                add(n + "-named", variant, "explicit", n, sha("$" + n + " " + prompt))
    return rows


def build_matrix(cases, pins, seed):
    import re

    sealed = {c["focal"]: c["prompt"] for c in cases if c["variant"] == "sealed"}
    if (
        len(cases) != 142
        or len({c["prompt"] for c in cases}) != 142
        or any(
            not re.fullmatch("[0-9a-f]{64}", c[k])
            for c in cases
            for k in ("prompt", "fixture")
        )
    ):
        raise ValueError("invalid trial set")
    if digest(cases) != digest(cases_for(sealed, cases[0]["fixture"])):
        raise ValueError("unblinded or mismatched definitions")
    if (
        set(pins) != PINS - {"case", "variant", "repeat", "prompt", "fixture"}
        or type(seed) is not int
        or any(
            not isinstance(pins[k], str)
            or not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", pins[k])
            for k in ("host", "model", "sampling", "access", "rubric", "tools")
        )
        or any(
            type(pins[k]) != int or pins[k] < 1 for k in ("turns", "tokens", "seconds")
        )
    ):
        raise ValueError("invalid pins")
    rng = random.Random(seed)
    pairs = []
    for case in cases:
        for repeat in range(1, 4):
            pin = (
                pins
                | {k: case[k] for k in ("case", "variant", "prompt", "fixture")}
                | {"repeat": repeat}
            )
            pair = [{"case": case, "pins": pin, "arm": a} for a in ARMS]
            rng.shuffle(pair)
            pairs.append(pair)
    rng.shuffle(pairs)
    return [r for pair in pairs for r in pair]


def check_matrix(matrix, cases, pins, seed):
    if digest(matrix) != digest(build_matrix(cases, pins, seed)):
        raise ValueError("matrix drift")
