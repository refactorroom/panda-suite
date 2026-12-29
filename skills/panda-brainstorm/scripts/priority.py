"""Read-only example for one checkout slot. Supply a JSON comparison on stdin.

Value is expected additional completions in one month. Delay is completions
forgone per week. Do not add the two. Effort and capacity use engineer-days.
Use this rule only when the decision owner agrees to these gates and units.
"""

import json
import sys


def known(value):
    return isinstance(value, str) and value.strip().lower() not in ("", "unknown")


def compare(brief):
    if not isinstance(brief, dict):
        brief = {}
    capacity = brief.get("capacity_days")
    ready = brief.get("ready")
    rows = brief.get("options")
    if (type(capacity) is not int or capacity < 0
            or not isinstance(ready, list) or not all(map(known, ready))
            or not isinstance(rows, dict) or "no-change" not in rows):
        return {"ranked": [], "blocked": {}, "proposed": [], "unknown": {
            "brief": "Confirm capacity, ready dependencies and the no-change baseline with delivery."
        }}
    blocked, unknown, scores = {}, {}, {}
    for name, row in rows.items():
        if not known(name) or not isinstance(row, dict):
            unknown[name] = "Ask the owner to identify the request and supply its estimates."
            continue
        effort = row.get("effort_days")
        dependencies = row.get("dependencies")
        checks = {
            "source": known(row.get("source")),
            "value": type(row.get("value")) is int and row["value"] >= 0,
            "delay": type(row.get("delay")) is int and row["delay"] >= 0,
            "risk": row.get("risk") in ("low", "medium", "high"),
            "confidence": row.get("confidence") in ("low", "medium", "high"),
            "effort_days": isinstance(effort, list) and len(effort) == 2
            and all(type(n) is int for n in effort) and 0 <= effort[0] <= effort[1],
            "dependencies": isinstance(dependencies, list)
            and all(map(known, dependencies)),
        }
        gaps = [key for key, valid in checks.items() if not valid]
        if gaps:
            unknown[name] = "Ask the owner for evidence of " + ", ".join(gaps)
            continue
        reasons = []
        if row["risk"] == "high":
            reasons.append("reduce risk")
        if row["confidence"] == "low":
            reasons.append("validate estimate")
        if effort[1] > capacity:
            reasons.append(f"{effort[1]} engineer-days exceed {capacity}")
        reasons.extend("waiting for " + d for d in dependencies if d not in ready)
        if reasons:
            blocked[name] = reasons
        else:
            scores.setdefault((row["delay"], row["value"]), []).append(name)

    tiers = [sorted(scores[key]) for key in sorted(scores, reverse=True)]
    return {"ranked": tiers, "blocked": blocked, "unknown": unknown,
            "proposed": tiers[0] if tiers and not unknown else []}


if __name__ == "__main__":
    print(json.dumps(compare(json.load(sys.stdin))))
