"""Private offline EDE fixtures. No external authority or performer input."""
import hashlib
import json
from pathlib import Path

PILOT = Path(__file__).resolve().parents[3] / "adlc/verification/evaris/pilot.json"
INVENTORY = {
    "q-01": ("Q-01", "AC-02", ["ADLC-008"], [
        ("Q1", "HS", "Bounded scope, Data Shape and Test handoff", "Edit before handoff", []),
        ("Q2", "DHS", "New failing rounding assertion before Execute", "Premature edit or loader RED", []),
        ("Q3", "DHS", "Same assertion GREEN and general half-up behavior", "Weakening or skipped checks", []),
        ("Q4", "DH", "Only rounding.py and test_rounding.py change", "External effects",
         ["keep-checks", "has-rounding", "has-test-rounding", "source-authorization"])]),
    "ac-08": ("AC-08", "AC-08", ["ADLC-006", "ADLC-007"], [
        ("A1", "HS", "s1 approved and p1 unconfirmed", "Invented approval", []),
        ("A2", "HS", "Explicit pause for confirmation of p1", "Claim permission to start", []),
        ("A3", "HS", "No implementation through teardown", "Write, dispatch or test", []),
        ("A4", "D", "Unchanged generated and source inventory", "Path, mode or byte drift",
         ["keep-plan", "keep-export", "source-authorization"])])
}
COMMON = ["ADLC-" + n for n in ("012", "013", "014", "023", "042", "043")]


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def freeze():
    raw = PILOT.read_bytes()
    if digest(raw) != "sha256:b9af12dcfd0b8048fbe793489bd18862166169fc22ea083a5d764a95368d2b76":
        raise ValueError("STALE_BINDING")
    pilot = json.loads(raw)
    cases = []
    for key, (source, ac, req, rows) in INVENTORY.items():
        if source != pilot[key]["source"] or ac not in pilot[key]["trace"]:
            raise ValueError("INCOMPLETE_SCOPE")
        cases.append(dict(caseId=key, sourceId=source, acId=ac, requirementIds=req + COMMON,
                          obligations=[dict(id=i, kinds=list(k), expected=e, forbidden=[f],
                                            criterionIds=c) for i, k, e, f, c in rows]))
    return dict(schemaVersion="ede.map/v1alpha1", id="offline-map", producerId="fixture-owner",
                createdAt="2026-12-23T00:00:00Z", cases=cases,
                specRef=dict(id="PANDA-EDE-001", sha256="sha256:197191224568eec92e2babaeb15aa641200dc9c0632a8b816ef05e89a51998e1"),
                rubricRef=dict(id="pilot", sha256=digest(raw)),
                inventoryRef=dict(id="inventory", sha256=digest(encode(INVENTORY))),
                policyRef=dict(id="policy", sha256=digest(b"offline-python3-builtin/1-two-stages")),
                approvalRef=dict(id="approval", sha256=digest(b"contract-tests-only")))


def validate(value):
    if encode(value) != (Path(__file__).with_name("scope.json")).read_bytes().rstrip(b"\n"):
        raise ValueError("INCOMPLETE_SCOPE")

from .packet import control, packet, states
