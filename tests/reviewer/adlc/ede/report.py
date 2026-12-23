"""Private, offline-only display for the Evaris report. Never ingest a verdict."""
from collections import Counter
from . import COMMON, INVENTORY


def render(report, expected_group):
    if report["Group"] != expected_group or len(report["Cells"]) != 2:
        raise ValueError("STALE_BINDING")
    rows = []
    acs, obligations = Counter(), Counter()
    for (key, (source, ac, req, expected)), cell in zip(INVENTORY.items(), report["Cells"]):
        if (key, ac, req + COMMON) != (cell["Case"], cell["AC"], cell["Requirements"]):
            raise ValueError("INCOMPLETE_SCOPE")
        ids = [r[0] for r in expected]
        decision = cell["Decision"]
        if decision is None:
            if cell["Missing"] != ids or not cell["Reason"]:
                raise ValueError("INCOMPLETE_SCOPE")
            acs["UNKNOWN"] += 1
            obligations["UNKNOWN"] += 4
            rows.append(f"{source} {ac} {ids} {cell['Reason']}")
            continue
        if [o["id"] for o in decision["obligations"]] != ids:
            raise ValueError("INCOMPLETE_SCOPE")
        status = {"PASS": "SATISFIED", "FAIL": "VIOLATED", "INCONCLUSIVE": "UNKNOWN"}
        acs[status[decision["verdict"]]] += 1
        rows.append(f"{req + COMMON} {source} {ac} {decision['subjectRef']} {decision['id']} "
                    f"{decision['verdict']} {decision['reasons']} {decision['reviewRefs']} "
                    f"{decision['stageStates']} {decision['limitations']}")
        for row in decision["obligations"]:
            obligations[row["status"]] += 1
            paths = [(x["artifactRef"], x["locator"]) for x in cell["Trace"] or []
                     if x["obligationId"] == row["id"]]
            rows.append(f"{row['id']} {row['status']} {row['reasons']} {row['evidenceRefs']} {paths}")
    if acs != Counter(report["ACs"]) or obligations != Counter(report["Obligations"]):
        raise ValueError("INCOMPLETE_SCOPE")
    expected = "FAIL" if acs["VIOLATED"] else "INCONCLUSIVE" if acs["UNKNOWN"] else "PASS"
    if report["Verdict"] != expected:
        raise ValueError("INVALID_RECORD")
    return "\n".join(["SYNTHETIC ONLY", str(expected_group), report["Verdict"],
                      f"ACs / 2 {report['ACs']}", f"Obligations / 8 {report['Obligations']}", *rows])
