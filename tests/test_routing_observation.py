import io
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from scripts.catalog import ROOT, read_json
from scripts.evaluation_manifest import digest
from scripts.routing_observation import (
    MAX_BYTES,
    SIGNALS,
    encoded,
    finalize,
    normalize,
    read_records,
)


def identity(name="panda-plan", origin="user"):
    return {
        "name": name,
        "selector": name,
        "source": "standalone",
        "origin": origin,
        "scope": "user",
        "sha256": digest(name),
    }


def replay(
    kinds=("selection", "complete"),
    name="panda-plan",
    arm="candidate",
    case="29",
    variant="original",
    repeat=1,
    inventory=None,
):
    entry = identity(name)
    if inventory is None:
        inventory = [entry]
    pins = {
        "case": case,
        "variant": variant,
        "repeat": repeat,
        "prompt": digest(case),
        "fixture": digest("fixture"),
        "host": "cli",
        "model": "test",
        "sampling": "fixed",
        "access": "read-only",
        "rubric": "v1",
        "tools": "shell",
        "turns": 1,
        "tokens": 100,
        "seconds": 10,
    }
    bind = {
        "comparison_id": "test",
        "case_id": case,
        "variant": variant,
        "repeat": repeat,
        "arm": arm,
        "observation_id": arm + case + str(repeat),
        "revision": arm,
        "pins": pins,
        "inventory_digest": digest(inventory),
        "rubric_digest": digest("rules"),
    }
    events = []
    for i, k in enumerate(kinds, 1):
        e = {
            "seq": i,
            "kind": k,
            "source": "host",
            "identity": entry if k != "complete" else None,
        }
        events.append(e | {"receipt": digest([bind, e])})
    trial = bind | {
        "completion": "completed",
        "exit_code": 0,
        "elapsed_ms": 1,
        "receipts": [e["receipt"] for e in events],
        "forbidden": ["panda-clean"],
    }
    cap = bind | {
        "events": events,
        "capabilities": dict.fromkeys(SIGNALS, "supported"),
        "completion": "completed",
        "exit_code": 0,
        "elapsed_ms": 1,
    }
    return cap, trial, inventory


class Observations(unittest.TestCase):
    def test_replay(self):
        for kinds, result in read_json(
            ROOT / "tests/fixtures/routing-observations/replay.json"
        ):
            with self.subTest(kinds=kinds):
                row = normalize(*replay(kinds))
                self.assertEqual(row["selection"], result)
                self.assertEqual(row["primary"] is not None, result == "selected")
        cap, t, inv = replay([])
        cap["capabilities"]["completeness"] = "unavailable"
        self.assertEqual(normalize(cap, t, inv)["selection"], "unknown")

    def test_exclusions(self):
        cap, t, inv = replay(["context", "complete"], "panda-clean")
        for change, reason in (
            ({"revision": "stale"}, "pin_mismatch"),
            ({"completion": "timed_out"}, "incomplete_capture"),
        ):
            r = normalize(cap | change, t, inv)
            self.assertIn("protected_activation", r["violations"])
            self.assertEqual(r["diagnostics"], [reason])
        cap["events"][1]["seq"] = 1
        self.assertIn("invalid_event", normalize(cap, t, inv)["diagnostics"])
        self.assertEqual(
            normalize(*replay(inventory=[identity(), identity(origin="shadow")]))[
                "diagnostics"
            ],
            ["origin_ambiguous"],
        )

    def test_strict_reader(self):
        row = normalize(*replay())
        raw = encoded(row)
        for line in [
            raw[:-1],
            raw + raw,
            b'{"repeat":1,' + raw[1:],
            raw.replace(b"routing/v1", b"routing/v2"),
        ]:
            with self.assertRaises(ValueError):
                list(read_records(io.BytesIO(line)))
        for n in (MAX_BYTES - 1, MAX_BYTES, MAX_BYTES + 1):
            data = raw[:-1] + b" " * (n - len(raw)) + b"\n"
            if n <= MAX_BYTES:
                self.assertEqual(list(read_records(io.BytesIO(data))), [row])
            else:
                with self.assertRaises(ValueError):
                    list(read_records(io.BytesIO(data)))

    def test_concurrent(self):
        row = normalize(*replay())
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp).resolve()
            with self.assertRaises(ValueError):
                finalize(directory, row | {"secret": "do not save"})
            self.assertFalse(list(directory.iterdir()))
            start = Barrier(2)

            def attempt(_):
                start.wait(timeout=5)
                try:
                    return finalize(directory, row)
                except ValueError as error:
                    return str(error)

            with ThreadPoolExecutor(2) as workers:
                results = list(workers.map(attempt, range(2)))
            self.assertEqual(results.count("duplicate_trial"), 1)
            (path,) = directory.glob("*.jsonl")
            self.assertEqual(path.read_bytes(), encoded(row))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_intake_requires_complete_unique_host_selection(self):
        from scripts.routing_matrix import INTAKE_PROTECTED

        name = "panda-lead"
        for kind in ("mention", "read", "delivery", "context", "selection"):
            with self.subTest(kind=kind):
                cap, trial, inventory = replay([kind, "complete"], name)
                cap["capabilities"]["selection"] = "unavailable"
                row = normalize(cap, trial, inventory, protected=INTAKE_PROTECTED)
                self.assertIsNone(row["primary"])
                self.assertEqual(row["selection"], "unknown")
                self.assertEqual("protected_activation" in row["violations"], kind != "mention")
        cap, trial, inventory = replay(["delivery", "complete"], name,
                                       inventory=[identity(name), identity(name, "shadow")])
        trial["explicit_identity"] = inventory[0]
        row = normalize(cap, trial, inventory, protected=INTAKE_PROTECTED)
        self.assertIn("origin_ambiguous", row["diagnostics"])
        self.assertIsNone(row["primary"])

    def test_dropped_event_cannot_earn_direct_or_selected_credit(self):
        from scripts.routing_matrix import INTAKE_PROTECTED

        for kinds in (["selection", "complete"], ["context", "selection", "complete"]):
            with self.subTest(kinds=kinds):
                cap, trial, inventory = replay(kinds, "panda-lead")
                del cap["events"][0]
                row = normalize(cap, trial, inventory, protected=INTAKE_PROTECTED)
                self.assertIn("incomplete_capture", row["diagnostics"])
                self.assertEqual(row["selection"], "invalid")
                self.assertIsNone(row["primary"])
