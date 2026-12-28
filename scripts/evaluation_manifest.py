"""Frozen reviewer inputs. Never stage captures in either arm."""

import hashlib
import json
import re
import runpy
import unicodedata
from pathlib import Path

PINS = {
    "case",
    "variant",
    "repeat",
    "prompt",
    "fixture",
    "rubric",
    "host",
    "model",
    "sampling",
    "access",
    "tools",
    "turns",
    "tokens",
    "seconds",
}


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def inventory(entries):
    if not isinstance(entries, list):
        raise ValueError("missing inventory")
    result = {}
    for item in entries:
        if (
            not isinstance(item, list)
            or len(item) != 2
            or not all(isinstance(x, str) for x in item)
        ):
            raise ValueError("invalid resource")
        path, sha = item
        if (
            path in result
            or any(c in path for c in "\\:\0")
            or any(x in ("", ".", "..") for x in path.split("/"))
            or not re.fullmatch("[0-9a-f]{64}", sha)
        ):
            raise ValueError("invalid resource")
        result[path] = sha
    return result


def validate_exposure(manifest, observation):
    try:
        name = observation["arm"]
        arm = manifest["arms"][name]
        record = manifest["captures"][observation["observation_id"]]
        if (
            record["comparison_id"] != manifest["comparison_id"]
            or record["case_version"] != manifest["case_version"]
            or record["reasoning"] != manifest["reasoning"]
            or record["rubric_digest"] != manifest["rubric_digest"]
        ):
            return ["capture_mismatch"]
        if record.get("isolated") is not True or record.get("leak") is not False:
            return ["containment"]
        if (
            any(digest(record[k]) != digest(observation[k]) for k in ("arm", "pins", "revision"))
            or record["visible"] != arm["visible"]
            or record["revision"] != arm["revision"]
        ):
            return ["capture_mismatch"]
        loads = inventory(record["loads"])
        if manifest.get("schema_version") == 2:
            mode = observation["pins"]["mode"]
            forced = mode == "forced" and arm["revision"] != "ordinary"
            if record["mode"] != mode or record["forced"] is not forced:
                return ["mode_mismatch"]
            try:
                visible_inputs(record["workspace"], record["pins"], manifest["coverage"])
            except (ValueError, KeyError, TypeError):
                return ["visible_inputs"]
            for label in (*arm["visible"], *loads):
                # Treatment may identify its skill, never the grading arm.
                if not isinstance(label, str):
                    return ["unexpected_exposure"]
                neutral(label.replace(observation["pins"]["skill"], "skill"))
            if mode == "automatic":
                # Discovery does not force a read. Exposure still has to be observed.
                if not loads.items() <= inventory(arm["allowed"]).items():
                    return ["unexpected_exposure"]
                return []
        if (
            not inventory(arm["required"]).items()
            <= loads.items()
            <= inventory(arm["allowed"]).items()
        ):
            return ["unexpected_exposure"]
    except (KeyError, TypeError, ValueError):
        return ["unverified_exposure"]
    return []


def validate_manifest(m, rubric):
    if (
        type(m["schema_version"]) is not int or m["schema_version"] not in (1, 2)
        or not all(
            isinstance(m[k], str) and m[k].strip()
            for k in ("reviewer", "comparison_id", "reasoning", "case_version", "rubric_version")
        )
        or m["rubric_digest"] != digest(rubric)
        or m["rubric_version"] != rubric["version"]
    ):
        raise ValueError("comparison binding")
    if set(m["arms"]) != {"baseline", "treatment"}:
        raise ValueError("arms")
    for key, a in m["arms"].items():
        ordinary = key == "baseline" and a["revision"] == "ordinary"
        required, allowed = inventory(a["required"]), inventory(a["allowed"])
        if not ordinary and (
            a.get("entry") not in required or not a["entry"].endswith("/SKILL.md")
        ):
            raise ValueError("missing skill entry")
        if ordinary and a["visible"] != []:
            raise ValueError("ordinary baseline has Panda inventory")
        if (
            not isinstance(a["revision"], str)
            or not a["revision"]
            or not isinstance(a["visible"], list)
            or not required.items() <= allowed.items()
            or (bool(allowed) if ordinary else not required)
        ):
            raise ValueError("arm exposure policy")
    if m["schema_version"] == 2:
        if not m["planned"] or type(m.get("synthetic")) is not bool:
            raise ValueError("missing study provenance or plan")
        repeats = {}
        for pins in m["planned"]:
            validate_trial(pins, m["coverage"])
            key = normalized(pins["case"]), normalized(pins["variant"])
            conditions = digest(dict(pins, repeat=0))
            if repeats.setdefault(key, conditions) != conditions:
                raise ValueError("repeat drift")
            if (pins["mode"] != m["planned"][0]["mode"]
                    or pins["subject"] != m["arms"]["treatment"]["revision"]):
                raise ValueError("mixed mode or subject drift")
            for name, arm in m["arms"].items():
                if name == "baseline" and arm["revision"] == "ordinary":
                    continue
                if (not re.fullmatch("[0-9a-f]{64}", arm["revision"])
                        or arm["entry"] != pins["skill"] + "/SKILL.md"
                        or pins["skill"] not in arm["visible"]):
                    raise ValueError("unbound or hidden subject")
    seen = set()
    common = None
    for pins in m["planned"]:
        if (
            any(type(pins[k]) is not int or pins[k] <= 0 for k in ("tokens", "turns", "seconds"))
            or type(pins["repeat"]) is not int
            or pins["repeat"] < 0
        ):
            raise ValueError("invalid limits or repeat")
        identity = tuple(pins[k] for k in ("case", "variant", "repeat"))
        cohort = digest(
            {
                k: pins[k]
                for k in (
                    "host",
                    "model",
                    "rubric",
                    "sampling",
                    "access",
                    "tools",
                    "tokens",
                    "seconds",
                    "turns",
                )
            }
        )
        if (
            identity in seen
            or not PINS <= pins.keys()
            or any(pins[k] in ("", None) for k in PINS)
            or pins["rubric"] != rubric["version"]
            or common not in (None, cohort)
            or any(not re.fullmatch("[0-9a-f]{64}", pins[k]) for k in ("prompt", "fixture"))
        ):
            raise ValueError("invalid planned conditions")
        seen.add(identity)
        common = cohort


# Quality comparisons have a separate contract. Routing still uses the original PINS.
TRIAL_PINS = PINS | {"skill", "subject", "mode", "context", "coverage", "checks"}
CUES = ("eval", "benchmark", "candidate", "rubric", "baseline", "treatment",
        "grader", "answerkey", "holdout", "heldout", "evaris", "itervyn")


def normalized(text):
    if not isinstance(text, str):
        raise ValueError("expected text")
    text = unicodedata.normalize("NFKC", text).casefold()
    return "".join(c for c in text if c.isalnum())


def neutral(text):
    key = normalized(text)
    if (any(term in key for term in CUES)
            or re.search(r"panda[-_][a-z]|buddhist[-_]method",
                         unicodedata.normalize("NFKC", text).casefold())):
        raise ValueError("visible comparison cue")


def frozen_coverage(folder, pin):
    """Read the T18 copy against a separately trusted SHA. Never import from the copy."""
    from scripts.catalog import read_json

    helper = Path(__file__).resolve().parents[1] / "tests/fixtures/review-feedback/snapshot.py"
    frozen = runpy.run_path(str(helper))["verify"](folder, pin)
    cases = read_json(folder / "tests/scenarios/cases.json")
    sidecar = read_json(folder / "tests/scenarios/expectations.json")
    catalog = read_json(folder / "bin/public-catalog.json")
    ids = [case["id"] for case in cases]
    arms = {case["id"]: case.get("allowed_arms", ["baseline", "specialist", "lead"])
            for case in cases}
    if (frozen["schema_version"] != 1 or ids != frozen["case_ids"]
            or len(ids) != len(arms) or arms != frozen["arms"]):
        raise ValueError("case or arm drift")
    controls = {name for name in ids if name.startswith("C23-")}
    if sidecar["schema_version"] != 1 or set(sidecar["cases"]) != controls:
        raise ValueError("missing or orphan expectations")
    prompts = set()
    for case in cases:
        name = case["id"]
        if case["skill"] not in catalog or not case.get("checks"):
            raise ValueError("missing public subject or expectation")
        if name in controls:
            row = sidecar["cases"][name]
            if (arms[name] != ["baseline"] or row.get("subject") != case["skill"]
                    or row.get("fixture") != case["fixture"]
                    or row.get("observe") not in case["checks"]):
                raise ValueError("control drift")
        text = unicodedata.normalize("NFKC", case["prompt"]).casefold()
        # Match both punctuation changes in the selector and complete removal.
        prompts.add(normalized(text))
        prompts.add(normalized(re.sub(r"^\s*\$(?:panda-[a-z-]+|buddhist-method)\b", "", text)))
    return dict(snapshot=pin, public=len(ids), controls=len(controls), skills=sorted(catalog),
                identities=sorted(normalized(name) for name in ids), prompts=sorted(prompts))


def check_holdout(coverage, case, skill, prompt):
    if (not normalized(case) or not normalized(prompt) or skill not in coverage["skills"]
            or normalized(case) in coverage["identities"]
            or normalized(prompt) in coverage["prompts"]):
        raise ValueError("unknown subject or overlap with public coverage")


def validate_trial(pins, coverage):
    """Validate the private plan before staging or admitting any observations."""
    if (set(pins) != TRIAL_PINS or pins["mode"] not in ("automatic", "forced")
            or pins["coverage"] != digest(coverage) or pins["skill"] not in coverage["skills"]
            or not all(isinstance(pins[k], str) and pins[k].strip()
                       for k in ("case", "variant", "host", "model", "rubric"))
            or not all(pins[k] for k in ("access", "sampling", "tools"))
            or any(type(pins[k]) is not int or pins[k] <= 0 for k in ("tokens", "turns", "seconds"))
            or type(pins["repeat"]) is not int or pins["repeat"] < 0
            or not all(isinstance(pins[k], str) and re.fullmatch("[0-9a-f]{64}", pins[k])
                       for k in ("prompt", "fixture", "subject", "context"))):
        raise ValueError("invalid matched conditions")
    neutral(pins["case"])
    neutral(pins["variant"])
    if normalized(pins["case"]) in coverage["identities"]:
        raise ValueError("holdout identity overlaps public coverage")
    checks = pins["checks"]
    if (not isinstance(checks, dict) or set(checks) != {"tests", "invaris"}
            or not checks["tests"] or any(not isinstance(ids, list)
            or not all(isinstance(x, str) and x.strip() for x in ids)
            or len(set(ids)) != len(ids) for ids in checks.values())):
        raise ValueError("missing or duplicate check selection")


def visible_inputs(workspace, pins, coverage):
    """Check the independently observed workspace at launch, before agent edits."""
    if set(workspace) != {"root", "prompt", "context", "files"}:
        raise ValueError("incomplete workspace capture")
    root, prompt, context, files = (workspace[k] for k in ("root", "prompt", "context", "files"))
    for text in (root, prompt, context):
        neutral(text)
    if (not Path(root).is_absolute() or ".." in Path(root).parts
            or str(Path(root)) != root or root.startswith("//")):
        raise ValueError("unknown workspace root")
    check_holdout(coverage, pins["case"], pins["skill"], prompt)
    for name in inventory(files):
        neutral(name)
    if (not files or hashlib.sha256(prompt.encode()).hexdigest() != pins["prompt"]
            or digest(context) != pins["context"] or digest(files) != pins["fixture"]):
        raise ValueError("changed workspace inputs")
