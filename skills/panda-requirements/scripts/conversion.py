"""Read-only acceptance example. Supply a measurement plan and observations as JSON.

The target is an absolute conversion rate in basis points (10000 = 100%).
The guardrail limits duplicate charges in the same eligible checkout cohort.
A ship result is evidence for the owner, never release or write authority.
"""

import json
import sys


def evaluate(plan, observation):
    if not isinstance(plan, dict) or not isinstance(observation, dict):
        return {"result": "unknown", "probe": "Request the measurement plan and event export."}
    def missing(field):
        text = plan.get(field)
        return not isinstance(text, str) or text.strip().lower() in ("", "unknown")

    # A known safety breach stands even if the conversion rate is unavailable.
    for field in ("source", "cohort", "window"):
        if missing(field) or observation.get(field) != plan[field]:
            return {"result": "unknown", "probe": "Reconcile " + field + " with the owner."}
    limit = plan.get("max_duplicate_charges")
    if type(limit) is not int or limit < 0:
        return {"result": "unknown", "probe": "Confirm max_duplicate_charges with the owner."}
    duplicates = observation.get("duplicate_charges")
    if type(duplicates) is int and duplicates > limit:
        return {"result": "stop", "reason": "duplicate charge guardrail breached"}

    for field in ("owner", "numerator", "denominator"):
        if missing(field):
            return {"result": "unknown", "probe": "Confirm " + field + " with the decision owner."}
    for field in ("baseline_bps", "target_bps"):
        value = plan.get(field)
        if type(value) is not int or not 0 <= value <= 10000:
            return {"result": "unknown", "probe": "Verify " + field + " against the approved plan."}
    converted = observation.get("converted")
    eligible = observation.get("eligible")
    if (observation.get("complete") is not True
            or any(type(n) is not int or n < 0 for n in (converted, eligible, duplicates))
            or not eligible or converted > eligible):
        return {"result": "unknown", "probe": "Reconcile telemetry and eligible checkout counts."}
    if converted * 10000 < plan["target_bps"] * eligible:
        return {"result": "stop", "reason": "conversion below target"}
    return {"result": "ship", "reason": "target met and guardrail satisfied"}


if __name__ == "__main__":
    data = json.load(sys.stdin)
    if not isinstance(data, dict):
        data = {}
    print(json.dumps(evaluate(data.get("plan"), data.get("observation"))))
