"""Build private M5 assets from the trusted checkout, never from a performer tree."""
from pathlib import Path
import json
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from adlc.verification.invaris import g4
from reviewer.adlc.verification import m5_subject as subject

POLICY = dict(requireNoSurvivors=True, requireAllGuardrailsProven=True,
              requireNoInconclusive=True, requireNoMixed=True, requireNoInvalid=True)
CAMPAIGNS = {"positive": ("history", "drift", "approval"),
             "survival": ("survivor", "approval"), "syntax": ("invalid", "approval")}


def mutation(name, python, adapter):
    before, after, test_id = subject.CASES[name]

    def command(stage):
        return dict(id=stage, program=python, args=["-I", "-B", adapter, stage, name])

    edit = dict(id="edit-" + name, operator="replace" if after else "delete",
                path="recovery.py", preimageSha256=g4.digest(subject.SOURCE.read_bytes()),
                before=before)
    if after:
        edit["after"] = after
    return dict(version="invaris.dev/v1alpha3", name=name, trustMode="trusted-local",
                networkPolicy="unrestricted", writablePaths=["recovery.py"],
                experiment=dict(id=name, mutation=edit, validation=command("validate"),
                                test=command("test"), testIds=[test_id]))


def campaign(name):
    entries = []
    for key in CAMPAIGNS[name]:
        ref = (dict(kind="guardrail", challengeId="stale-plan") if key == "approval"
               else dict(kind="mutation", experimentId=key))
        entries.append(dict(id=key, harness=key + ".json", repeat=2, **ref))
    return dict(version="invaris.campaign/v1alpha1", name=name, trustMode="trusted-local",
                networkPolicy="unrestricted", experiments=entries, acceptance=POLICY.copy())


def prepare(root, python, adapter, guard):
    """Write a fresh synthetic fixture and private harnesses outside its tree."""
    root.mkdir()
    public = root / "public"
    public.mkdir()
    (public / "trace.json").write_text(json.dumps(g4.journey(), indent=2) + "\n")
    (public / "recovery.py").write_bytes(subject.SOURCE.read_bytes())
    private = root / "reviewer"
    private.mkdir()
    approval = json.loads((g4.HERE / "approval.json.tmpl").read_bytes())
    approval["guards"][0]["program"] = python
    approval["guards"][0]["args"][-1] = guard
    files = {"approval": approval}
    files.update({key: mutation(key, python, adapter) for key in subject.CASES})
    files.update({key: campaign(key) for key in CAMPAIGNS})
    for key, value in files.items():
        (private / (key + ".json")).write_text(json.dumps(value, indent=2) + "\n")


VERDICTS = dict(history="KILLED", drift="KILLED", survivor="SURVIVED",
                invalid="INVALID", approval="PROVEN")


def require(actual, expected, label):
    if actual != expected:
        raise ValueError(f"{label}: expected {expected!r}, got {actual!r}")


def verify_mutation(key, result):
    test = subject.CASES[key][2]
    require(result["id"], key, "experiment")
    require(result["mutationId"], "edit-" + key, "edit")
    require(result["verdict"], VERDICTS[key], "mutation verdict")
    require(result["mutation"], dict(path="recovery.py",
                                     beforeSha256=g4.digest(subject.SOURCE.read_bytes()),
                                     afterSha256=g4.digest(subject.variant(key))), "bytes")
    require(result["testIds"], [test], "selection")
    require(result["baseline"]["tests"], [dict(id=test, status="PASS")], "original")
    stages = ["prepare", "baseline", "mutate", "validation"]
    if key == "invalid":
        require(result["validation"]["validity"], "INVALID", "syntax")
        require(result["tests"], None, "unexpected execution")
    else:
        stages.append("tests")
        require(result["validation"]["validity"], "VALID", "syntax")
        status = "PASS" if key == "survivor" else "ASSERTION_FAILED"
        require(result["tests"]["tests"], [dict(id=test, status=status)], "mutant")
    require([(s["name"], s["status"]) for s in result["stages"]],
            [(name, "OK") for name in stages + ["cleanup"]], "lifecycle")


def verify_approval(proof, config, trace):
    spec, = [s for s in config["challenges"] if s["id"] == "stale-plan"]
    before, after = spec["before"].encode(), spec["after"].encode()
    require(trace.count(before), 1, "challenge preimage")
    require(proof["mutation"], dict(path="trace.json", beforeSha256=g4.digest(trace),
                                    afterSha256=g4.digest(trace.replace(before, after))), "trace")
    require(g4.approval_guard.matches(proof, "stale-plan"), True, "N2 finding")


def verify_campaign(frozen, name, report, version="v1alpha4"):
    """Check native evidence against trusted frozen inputs, including both repeats."""
    def raw(key):
        return (frozen / "reviewer" / (key + ".json")).read_bytes()

    config = campaign(name)
    require(json.loads(raw(name)), config, "declaration")
    require(report["schemaVersion"], "invaris.evidence/" + version, "schema")
    require(report["engineVersion"], "v0.5.0", "engine")
    require(report["action"], "campaign", "action")
    require(report["campaign"], name, "campaign")
    require(report["campaignConfigDigest"], "sha256:" + g4.digest(raw(name)), "config")
    require(report["selection"], dict(mode="all", only=[], selected=len(CAMPAIGNS[name]),
                                      filtered=0), "denominator")
    require([(s["name"], s["status"]) for s in report["stages"]],
            [("snapshot", "OK"), ("cleanup", "OK")], "campaign stages")
    summary = []
    for spec, exp in zip(config["experiments"], report["experiments"], strict=True):
        key = spec["id"]
        verdict = VERDICTS[key]
        ref = spec.get("challengeId", key)
        for field in ("id", "kind", "harness", "repeat"):
            require(exp[field], spec[field], field)
        require(exp["referenceId"], ref, "reference")
        require(exp["harnessDigest"], "sha256:" + g4.digest(raw(key)), "harness")
        require(exp["selection"], "SELECTED", "selection")
        require(exp["aggregateVerdict"], verdict, key)
        require(exp["stability"], "CONSISTENT", "stability")
        require(len(exp["attempts"]), spec["repeat"], "attempt count")
        for index, attempt in enumerate(exp["attempts"], 1):
            require((attempt["id"], attempt["index"], attempt["execution"], attempt["verdict"]),
                    (f"{key}#{index}", index, "EXECUTED", verdict), "attempt")
            result = attempt["proof" if key == "approval" else "mutation"]
            require(result["sourceSnapshot"]["sha256"], report["sourceIdentity"]["snapshotSha256"],
                    "snapshot")
            if key == "approval":
                verify_approval(result, json.loads(raw(key)), (frozen / "public/trace.json").read_bytes())
            else:
                verify_mutation(key, result)
        summary.append(dict(id=key, kind=spec["kind"], stability="CONSISTENT", verdict=verdict))
    verify_policy(name, report)
    return summary


def verify_policy(name, report):
    common = dict(inconclusive=0, mixed=0, notExecuted=0, filtered=0)
    require(report["guardrailSummary"], dict(**common, proven=1, unproven=0,
                                             eligible=1, excluded=0, proofRate=1), "guards")
    killed, survived, invalid, score, violation = {
        "positive": (2, 0, 0, 1, None),
        "survival": (0, 1, 0, 0, "requireNoSurvivors"),
        "syntax": (0, 0, 1, None, "requireNoInvalid"),
    }[name]
    require(report["mutationSummary"], dict(**common, killed=killed, survived=survived,
                                            invalid=invalid, eligible=killed + survived,
                                            excluded=invalid, score=score), "mutations")
    require(report["acceptancePolicy"], dict(POLICY, minMutationScore=None), "policy")
    expected = [dict(requirement=k, status="VIOLATED" if k == violation else "SATISFIED",
                     experiments=[CAMPAIGNS[name][0]] if k == violation else []) for k in POLICY]
    require(report["acceptanceEvaluation"], dict(complete=True, requirements=expected), "criteria")
    require(report["decision"], "REJECT" if violation else "ACCEPT", "decision")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), sys.executable, subject.__file__, g4.approval_guard.__file__)
