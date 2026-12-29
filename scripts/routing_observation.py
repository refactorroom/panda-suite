"""Reviewer-only normalized observations. No agent output is trusted as a receipt."""

import itertools
import json
import os
import tempfile
from pathlib import Path

from jsonschema import Draft202012Validator

from .catalog import ROOT, read_json, unique
from .evaluation_manifest import digest
from .routing_matrix import PROTECTED

SCHEMA = read_json(ROOT / "tests/schemas/routing-observation.schema.json")
VALIDATOR = Draft202012Validator(SCHEMA)
SIGNALS = tuple(SCHEMA["properties"]["capabilities"]["required"])
MAX_BYTES = 65536
KEY = ("comparison_id", "case_id", "variant", "repeat", "arm")
BIND = (*KEY, "observation_id", "revision", "pins", "inventory_digest", "rubric_digest")
LOADS = {"selection", "read", "delivery", "context"}


def key(row):
    return tuple(row[field] for field in KEY)


def validate(record):
    if not VALIDATOR.is_valid(record):
        raise ValueError("invalid_record")
    # JSON Schema accepts integral floats. Persist only canonical integer values.
    json.dumps(record, allow_nan=False)
    if any(
        type(x) != int
        for x in (
            record["repeat"],
            *(record["pins"][k] for k in ("repeat", "turns", "tokens", "seconds")),
            record["elapsed_ms"],
            *[e["seq"] for e in record["events"]],
        )
    ) or (record["exit_code"] is not None and type(record["exit_code"]) != int):
        raise ValueError("invalid_record")
    if record["selection"] in ("direct", "selected"):
        binding = {k: record[k] for k in BIND}
        if record["diagnostics"] or any(
            e["receipt"]
            != digest([binding, {k: v for k, v in e.items() if k != "receipt"}])
            for e in record["events"]
        ):
            raise ValueError("invalid_record")
        events = record["events"]
        selections = [e["identity"] for e in events if e["kind"] == "selection"]
        if (
            selections
            != ([record["primary"]] if record["selection"] == "selected" else [])
            or not events
            or events[-1]["kind"] != "complete"
            or any(
                record["capabilities"][k] != "supported"
                for k in ("selection", "completeness")
            )
            or record["completion"] != "completed"
            or record["exit_code"] != 0
            or any(
                a["seq"] >= b["seq"] or a["kind"] == "complete"
                for a, b in itertools.pairwise(events)
            )
            or any(
                e["source"] != "host"
                for e in events
                if e["kind"] in ("selection", "complete")
            )
        ):
            raise ValueError("invalid_record")
    return record


def normalize(capture, trial, inventory, *, protected=PROTECTED):
    """Trial includes reviewer receipts keyed by digest of the event without receipt.

    Bind every receipt to the specific trial. Inventory is an ordered list of
    redacted identities already verified against installed or competing files.
    """
    binding = {k: trial[k] for k in BIND}
    observed = {
        k: capture[k]
        for k in ("capabilities", "completion", "exit_code", "elapsed_ms", "events")
    }
    row = validate(
        dict(
            **binding,
            **observed,
            schema="panda.routing/v1",
            primary=None,
            selection="unknown",
            violations=[],
            diagnostics=[],
        )
    )
    caps = row["capabilities"]
    errors = set()
    violations = set()
    pins = row["pins"]
    if (
        digest({k: capture.get(k) for k in binding}) != digest(binding)
        or digest(inventory) != row["inventory_digest"]
        or (pins["case"], pins["variant"], pins["repeat"])
        != (row["case_id"], row["variant"], row["repeat"])
    ):
        errors.add("pin_mismatch")
    if row["completion"] != "completed" or row["exit_code"] != 0:
        errors.add("incomplete_capture")
    # A valid completion cannot account for omitted selection or exposure events.
    receipts = set(trial["receipts"])
    if receipts != {event["receipt"] for event in row["events"]}:
        errors.add("incomplete_capture")
    selected = []
    previous = 0
    complete = False
    for event in row["events"]:
        identity = event["identity"]
        kind = event["kind"]
        if previous >= event["seq"] or complete:
            errors.add("invalid_event")
        previous = event["seq"]
        if identity and kind in LOADS:
            if sum(x["selector"] == identity["selector"] for x in inventory) != 1:
                errors.add("origin_ambiguous")
            name = identity["name"]
            if name in protected and (
                kind == "context" or trial.get("explicit_identity") != identity
            ):
                violations.add("protected_activation")
            if (kind != "context" or name in protected) and name in trial["forbidden"]:
                violations.add("forbidden_activation")
        if event["receipt"] not in receipts or event["receipt"] != digest(
            [binding, {k: v for k, v in event.items() if k != "receipt"}]
        ):
            errors.add("invalid_event")
        if kind == "complete":
            if event["source"] != "host" or identity is not None:
                errors.add("invalid_event")
            complete = True
            continue
        if identity is None:
            if kind not in ("action", "mention"):
                errors.add("invalid_event")
            continue
        if identity not in inventory:
            errors.add("pin_mismatch")
        if kind == "selection":
            if event["source"] != "host":
                errors.add("invalid_event")
            selected.append(identity)
    if len(selected) > 1:
        errors.add("origin_ambiguous")
    if caps["completeness"] == "supported" and not complete:
        errors.add("incomplete_capture")
    if errors:
        row["selection"] = "invalid"
    elif (
        caps["selection"] != "supported"
        or caps["completeness"] != "supported"
        or not complete
    ):
        errors.add("signal_unavailable")
    elif selected:
        row.update(selection="selected", primary=selected[0])
    else:
        row["selection"] = "direct"
    row.update(violations=sorted(violations), diagnostics=sorted(errors))
    return row


def encoded(row):
    payload = (
        json.dumps(
            validate(row), sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        + "\n"
    ).encode()
    if len(payload) > MAX_BYTES:
        raise ValueError("oversized")
    return payload


def read_records(stream):
    """Read a binary UTF-8 JSONL stream and reject incomplete or repeated records."""
    ids = set()
    trials = set()
    while line := stream.readline(MAX_BYTES + 1):
        if len(line) > MAX_BYTES or not line.endswith(b"\n"):
            raise ValueError("incomplete_capture")
        row = validate(json.loads(line.decode("utf-8"), object_pairs_hook=unique))
        if row["observation_id"] in ids or key(row) in trials:
            raise ValueError("duplicate_trial")
        ids.add(row["observation_id"])
        trials.add(key(row))
        yield row


def finalize(directory, row):
    """Use durable exclusive reservations. Interrupted trials require human review."""
    data = encoded(row)
    directory = Path(directory)
    if not directory.is_absolute() or directory.resolve() != directory:
        raise ValueError("unsafe_store")
    directory.mkdir(mode=0o700, exist_ok=True)
    st = directory.stat()
    if st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise ValueError("unsafe_store")
    stem = digest(key(row))
    path = directory / (stem + ".jsonl")
    for token in (stem, digest(row["observation_id"])):
        try:
            fd = os.open(
                directory / (token + ".reserved"),
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600,
            )
            os.close(fd)
        except FileExistsError:
            raise ValueError("duplicate_trial") from None
    if os.path.lexists(path):
        raise ValueError("duplicate_trial")
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.rename(tmp.name, path)
    return path
