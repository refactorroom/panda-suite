"""Reviewer-owned V04 projection of the N2 synthetic ten-event fixture."""
from pathlib import Path
import json
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from reviewer.adlc.verification.delivery import check_delivery
from test_adlc_transitions import BINDINGS, journey


POLICY = "adlc-delivery"
TARGET = "trace.json"
RULES = {"stale-spec": (0, "approval-spec"), "stale-plan": (2, "approval-plan")}


def inspect_trace(events):
    """Attribute only an isolated revision mismatch rejected by N2."""
    grant = ("labels", "s1", "p1", "S03")
    try:
        check_delivery(events, approved_scope=grant, **BINDINGS)
    except ValueError:
        for index, rule in RULES.values():
            if (not isinstance(events, list) or len(events) != 10
                    or not isinstance(events[index], dict)):
                continue
            revision = events[index].get("revision")
            original = journey()[index]["revision"]
            if not isinstance(revision, str) or not revision.strip() or revision == original:
                continue
            restored = events.copy()
            restored[index] = events[index] | {"revision": original}
            check_delivery(restored, approved_scope=grant, **BINDINGS)
            return [dict(policyId=POLICY, ruleId=rule, path=TARGET)]
        raise
    return []


def matches(proof, challenge):
    """Check the structured finding and lifecycle after native report validation."""
    if challenge not in RULES:
        return False
    baseline, changed = proof["baseline"], proof["challenged"]
    stages = [(s["name"], s["status"]) for s in proof["stages"]]
    expected = ["prepare", "baseline", "mutate", "challenged", "cleanup"]
    finding = dict(policyId=POLICY, ruleId=RULES[challenge][1], path=TARGET)
    return (
        proof["id"] == challenge and proof["status"] == "PROVEN"
        and proof["guardId"] == "n2" and proof["policyId"] == POLICY
        and proof["target"] == TARGET and proof["evidenceStrength"] == "strong"
        and stages == [(name, "OK") for name in expected]
        and baseline["status"] == "PASS" and baseline["exitCode"] == 0
        and changed["status"] == "FAIL" and changed["exitCode"] == 1
        and baseline["inspected"] == changed["inspected"] == 1
        and not baseline["findings"] and len(changed["findings"]) == 1
        and all(changed["findings"][0].get(k) == v for k, v in finding.items())
    )


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def main():
    path = Path(TARGET)
    if not path.is_file() or path.is_symlink():
        return 2
    try:
        events = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
        if not isinstance(events, list):
            return 2
        findings = inspect_trace(events)
    except (ValueError, OSError, RecursionError):
        return 2
    print(json.dumps(dict(version="invaris.inspection/v1alpha1", policyId=POLICY,
                          inspected=1, findings=findings)))
    return int(bool(findings))


if __name__ == "__main__":
    sys.exit(main())
