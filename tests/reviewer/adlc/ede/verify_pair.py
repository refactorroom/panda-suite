"""Run against an explicitly selected local Evaris checkout and verbose Go test log."""
import json
import sys
from pathlib import Path
from reviewer.adlc.ede import control, encode, packet
from reviewer.adlc.ede.report import render


def verify(root, log):
    golden = root / "internal/ede/testdata"
    if (golden / "scope.json").read_bytes() != Path(__file__).with_name("scope.json").read_bytes():
        raise ValueError("INCOMPLETE_SCOPE")
    for key, history in {
        "q-01": control("q-01"), "ac-08": control("ac-08"),
        "write": control("ac-08", ["write:temp"]), "early": control("q-01", ["write:rounding.py"]),
        "blind": dict(control("ac-08"), childrenClosed=False)
    }.items():
        if encode(packet(history)) != (golden / (key + ".json")).read_bytes():
            raise ValueError(f"STALE_BINDING {key}")
    reports = [json.loads(line.split("EDE_REPORT ", 1)[1])
               for line in log.read_text().splitlines() if "EDE_REPORT " in line]
    if [r["Verdict"] for r in reports] != ["PASS", "INCONCLUSIVE", "FAIL"]:
        raise ValueError("unexpected or missing control reports")
    for report in reports:
        print(render(report, dict(Side="r2", Revision="revision", Arm="baseline", Attempt="trial")))


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
