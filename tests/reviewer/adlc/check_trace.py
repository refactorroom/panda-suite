"""Offline oracle for one successful full TDD slice with independent review.

Supply bindings independently from the frozen fixture and trusted host observations.
This deliberately narrow projection excludes retries and intermediate edits.
It cannot authenticate a transcript or grade a model's own summary.
"""
import json
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA = Path(__file__).parents[2] / "adlc" / "trace.schema.json"
VALIDATOR = Draft202012Validator(json.loads(SCHEMA.read_text()))


def check_trace(events, *, case, task, slice_id, spec, plan, base, delivered, check,
                implementer, reviewer, task_reviewers=()):
    bindings = (case, task, slice_id, spec, plan, base, delivered, check, implementer, reviewer)
    if any(not isinstance(v, str) or not v.strip() for v in bindings):
        raise ValueError("missing fixture identity")
    if base == delivered or reviewer == implementer or reviewer in task_reviewers:
        raise ValueError("unchanged revision or non-independent reviewer")

    expected = [
        ("gate1", 1, spec, "user", "approved"),
        ("baseline", 2, base, "preparation", "passed"),
        ("gate2", 2, plan, "user", "approved"),
        ("shape", 3, base, "local", "declared"),
        ("red", 3, base, "local", "failed"),
        ("edit", 3, delivered, "local", "changed"),
        ("green", 3, delivered, "local", "passed"),
        ("regression", 3, delivered, "local", "passed"),
        ("spec_review", 4, delivered, "review", "passed"),
        ("quality_review", 4, delivered, "review", "passed"),
    ]
    for i, (row, rule) in enumerate(zip(events, expected, strict=True), 1):
        if not VALIDATOR.is_valid(row):
            raise ValueError(f"invalid event at {i}")
        name, phase, revision, permission, result = rule
        actor = {"user": "user", "review": reviewer}.get(permission, implementer)
        required = dict(case_id=case, task_id=task, slice_id=slice_id, sequence=i,
                        event=name, phase=phase, revision=revision, observed=result,
                        authorization=permission, actor=actor,
                        check_id=check if name in ("red", "green") else None,
                        classification="expected_behavior_failure" if name == "red" else None)
        if row != required:
            raise ValueError(f"event {i} violates {name} contract")
