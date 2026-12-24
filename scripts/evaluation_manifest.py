"""Frozen reviewer inputs. Never stage captures in either arm."""

import hashlib
import json
import re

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
        m["schema_version"] != 1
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
