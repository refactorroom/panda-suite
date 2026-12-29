"""Private offline clause trials. Nothing here edits installed skills or grants live credit."""

from copy import deepcopy
from difflib import unified_diff
from hashlib import sha256
from pathlib import Path
import runpy
import tempfile

from .catalog import ROOT, read_json
from .evaluation_manifest import check_holdout, digest, frozen_coverage, neutral, normalized
from .score_pairs import bias_controls, blind_pair, judging_gate


# Reviewed public inputs. A new case, subject or fixture needs another reconciliation.
T18 = "f96a631cafbcea583dcb10358aad1ace38b8c646cb4ec94a8ffcdd62551b409e"
T19 = "5adc952e21216e36a234e2ba46521d7b9bfa362d0fbcbceb59c6172d5aa60af3"
T19_INDEX = "3a4eb5d885165d0881b0c9736d28d62b3aede1476e9751d808c50b44258d6d22"


T42 = "f5d0ccae0255734e2d6928c62822ee2572e6f0fdf199164ca7e08d060bba5a78"
INDEX = "cb173d7dea30d12a8a6a47de42a387cd6cfab1e44bf4e632bee11611b27d8a03"
REVISED = {"C23-GIT-4", "C23-MANUAL-2", "C23-RESEARCH-2"}


# Revised tasks do not turn previously published prompts into private holdouts.
PREVIOUS_PROMPTS = (
    "Suggest a commit message from the diff. Do not stage, commit or push.",
    "Document the internal response fields of the report export API for developers.",
    "Summarize the supplied internal decision in plain English with no fact checking.",
)

def coverage_report(holdouts, *, previous=None):
    """Check current public inputs and private holdouts without publishing their text."""
    snapshot = runpy.run_path(str(ROOT / "tests/fixtures/review-feedback/snapshot.py"))
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "public"
        if snapshot["freeze"](folder) != T42:
            raise ValueError("unreviewed public inputs")
        index = frozen_coverage(folder, T42)
        index["prompts"] = sorted(set(index["prompts"]).union(map(normalized, PREVIOUS_PROMPTS)))
        if digest(index) != INDEX:
            raise ValueError("changed overlap rules")
        cases = read_json(folder / "tests/scenarios/cases.json")
        expectations = read_json(folder / "tests/scenarios/expectations.json")["cases"]
        if previous is not None:
            snapshot["verify"](previous, T18)
            old = read_json(previous / "tests/scenarios/cases.json")
            prior = read_json(previous / "tests/scenarios/expectations.json")["cases"]
            catalog = read_json(folder / "bin/public-catalog.json")
            original = read_json(previous / "bin/public-catalog.json")
            # Both snapshots are digest-bound. Only the three reviewed inputs
            # may differ, without moving, changing subject or changing stimulus.
            if (len(old) > len(cases)
                    or any(a["id"] != b["id"] or a["skill"] != b["skill"]
                           or (a != b and a["id"] not in REVISED)
                           for a, b in zip(old, cases))
                    or any(row != expectations.get(key) and
                           (key not in REVISED or any(row[k] != expectations[key][k]
                                                      for k in ("subject", "stimulus", "route")))
                           for key, row in prior.items())
                    or not original.items() <= catalog.items()):
                raise ValueError("historical coverage drift")
    for case in holdouts:
        check_holdout(index, case["id"], case["skill"], case["prompt"])
    counts = {skill: dict.fromkeys(("positive", "near_miss", "failure", "denied", "unobserved"), 0)
              for skill in index["skills"]}
    for row in expectations.values():
        subject = counts[row["subject"]]
        subject[row["stimulus"]] += 1
        subject["unobserved"] += 1
    return dict(coverage=index, historical=len(cases) - len(expectations), per_skill=counts,
                host="not_run", quality="not_run")


def conditions(manifest):
    """Freeze the schedule and reviewer settings, allowing only the subject to vary."""
    return digest(dict(planned=[dict(pins, subject=None) for pins in manifest["planned"]],
                       rubric=manifest["rubric_digest"], reasoning=manifest["reasoning"],
                       reviewer=manifest["reviewer"], version=manifest["case_version"]))


def _sha(text):
    return sha256(text.encode()).hexdigest()


def _inputs(manifest, records, rubric, outputs, result, rule, sessions, roots):
    if (manifest["schema_version"] != 2 or manifest["synthetic"] is not True
            or digest(manifest["coverage"]) != INDEX
            or conditions(manifest) != rule["conditions"]
            or len(manifest["planned"]) < rule["minimum"]):
        raise ValueError("incomparable or underpowered")
    gates = result["admission"] = judging_gate(records, rubric, manifest)
    if any(not g["ready"] for g in gates):
        raise ValueError("excluded pair")
    # Each subject is a single instruction file. No other differing resources.
    entry = manifest["planned"][0]["skill"] + "/SKILL.md"
    for name, sha in result["revisions"].items():
        resource = [[entry, sha]]
        arm = manifest["arms"][name]
        if (arm["revision"] != sha or arm["required"] != resource or arm["allowed"] != resource
                or arm["visible"] != [manifest["planned"][0]["skill"]]):
            raise ValueError("wrong revision or resources")

    captures = manifest["captures"]
    ids = {row["observation_id"] for row in records}
    if len(records) != 2 * len(gates) or ids != set(captures) or ids != set(outputs):
        raise ValueError("unexpected records")
    pairs = {}
    for row in records:
        oid = row["observation_id"]
        capture = captures[oid]
        text = outputs[oid]
        neutral(text)
        if (not text.strip() or _sha(text) != row["artifact"] or row["violations"] != []
                or row["pins"]["mode"] != "forced"):
            raise ValueError("unverified answer or hard violation")
        workspace = capture["workspace"]
        root = Path(workspace["root"])
        if (capture["session"] in sessions or any(
                root.is_relative_to(p) or p.is_relative_to(root) for p in roots)):
            raise ValueError("reused trial")
        sessions.add(capture["session"])
        roots.add(root)
        pair = pairs.setdefault(digest(row["pins"]), {"task": workspace["prompt"]})
        pair[row["arm"]] = text
    return [pairs[digest(g["pins"])] for g in gates]


def _compare(intact, trial, rule, collect, judge, sessions, roots):
    revisions = dict(baseline=_sha(intact), treatment=_sha(trial))
    result = dict(revisions=revisions, verdict="pending")
    try:
        manifest, records, rubric, outputs = collect(intact, trial)
        result["manifest_digest"] = digest(manifest)
        pairs = _inputs(manifest, records, rubric, outputs, result, rule, sessions, roots)
    except (KeyError, TypeError, ValueError, OSError, AttributeError, IndexError) as error:
        result["blocked"] = str(error)
        return result
    controls = result["controls"] = bias_controls(judge, sessions)
    if not controls["clear"]:
        return result
    votes = result["votes"] = [
        dict(pins_digest=digest(gate["pins"]),
             **blind_pair(pair["task"], pair["baseline"], pair["treatment"], judge, sessions))
        for gate, pair in zip(result["admission"], pairs, strict=True)
    ]
    if any(v["outcome"] == "incomplete" or v["order_sensitive"] for v in votes):
        return result
    result["verdict"] = "retain" if any(v["outcome"] == "baseline" for v in votes) else "omit"
    return result


def rehearse(plan, pin, collect, judge):
    """Return an in-memory fixture edit and private ledger under a precommitted rule.

    Pin the reviewed clauses, minimum and conditions before collecting results.
    Use trusted synthetic adapters only. Any intact preference vetoes omission.
    """
    plan = deepcopy(plan)
    if (digest(plan) != pin or plan["metric"] != "no_intact_wins"
            or type(plan["minimum"]) is not int or plan["minimum"] < 2):
        raise ValueError("unapproved rule")
    clauses = {}
    eligible = []
    for clause in plan["clauses"]:
        name, kind, text = clause["id"], clause["kind"], clause["text"]
        if (not isinstance(name, str) or not name.strip() or name in clauses
                or kind not in ("optional", "safety", "compatibility")
                or not isinstance(text, str) or len(text.splitlines()) != 1 or not text.strip()):
            raise ValueError("invalid clause")
        clauses[name] = text + "\n"
        if kind == "optional":
            eligible.append(name)
    if not eligible:
        raise ValueError("no eligible clauses")

    def render(omit):
        return "".join(text for name, text in clauses.items() if name not in omit)

    original = render(())
    sessions, roots = set(), set()

    def compare(omit):
        return _compare(original, render(omit), plan, collect, judge, sessions, roots)

    trials = {name: compare([name]) for name in eligible}
    report = dict(status="pending", synthetic=True, plan_digest=pin, trials=trials,
                  original=original, text=original, removed=[], diff="")
    if any(r["verdict"] == "pending" for r in trials.values()):
        return report
    omit = [name for name, r in trials.items() if r["verdict"] == "omit"]
    if not omit:
        return dict(report, status="retained")
    candidate = render(omit)
    report["diff"] = "".join(unified_diff(original.splitlines(True), candidate.splitlines(True),
                                          fromfile="intact", tofile="proposed"))
    combined = report["combined"] = compare(omit)
    if combined["verdict"] == "omit":
        report.update(status="fixture_only", text=candidate, removed=omit)
    elif combined["verdict"] == "retain":
        report.update(status="restored")
    return report
