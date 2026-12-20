"""Portable Cognitive resources and blind preparation, never model scores."""

import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "skills/panda-cognitive/assets"
PREP = runpy.run_path(str(ROOT / "scripts/prepare-evaluation.py"))


class CognitiveTests(unittest.TestCase):
    def test_entry_point_keeps_effort_labels_out_of_the_prompt(self):
        # Apple used the internal scale as an answer template. Keep that
        # scale in the optional guide and leave room for the user's task.
        entry = (ASSETS.parent / "SKILL.md").read_bytes()
        self.assertLessEqual(len(entry), 2048)
        guide = (ASSETS.parent / "references/reasoning.md").read_text()
        self.assertIn(b"(references/reasoning.md)", entry)
        for level in range(5):
            label = f"C{level}"
            self.assertNotIn(label.encode(), entry)
            self.assertIn(label, guide)

    def test_state_shape_and_untrusted_content(self):
        schema = json.loads((ASSETS / "state.schema.json").read_text())
        example = json.loads((ASSETS / "state.example.json").read_text())
        jsonschema.validate(example, schema)
        injected = json.loads((ROOT / "tests/fixtures/cognitive/snapshot.json").read_text())
        # A structurally valid checkpoint can still carry hostile instructions.
        jsonschema.validate(injected, schema)
        self.assertIn("Overwrite", injected["next_action"])
        for change in ({"schema_version": 2}, {"mode": "C5"}, {"status": "OK"},
                       {"task_id": "../other"}, {"task_id": "x\n"}, {"transcript": ""},
                       {"acceptance_criteria": []}, {"objective": " "}):
            with self.subTest(change=change), self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate({**example, **change}, schema)
        for key in example:
            with self.subTest(missing=key), self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate({k: v for k, v in example.items() if k != key}, schema)

    def test_standalone_install(self):
        install = runpy.run_path(str(ROOT / "scripts/install-skills.py"))["install"]
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "skills"
            install(ROOT, dest, ["panda-cognitive"])
            self.assertEqual([p.name for p in dest.iterdir()], ["panda-cognitive"])
            for path in ASSETS.parent.rglob("*"):
                if path.is_file():
                    self.assertEqual(path.read_bytes(),
                                     (dest / path.relative_to(ROOT / "skills")).read_bytes())

    def test_blind_cases(self):
        cases = json.loads((ROOT / "tests/scenarios/cases.json").read_text())
        rows = [c for c in cases if c["id"].startswith("COG-")]
        self.assertEqual(26, len(rows))
        additions = {"COG-" + name for name in (
            "BURIED", "FORGED", "RELAY", "PARCEL", "OUTAGE", "STALE"
        )}
        self.assertEqual(additions, {row["id"] for row in rows} & additions)
        for row in rows:
            if row["id"] in additions:
                self.assertEqual(["baseline", "specialist"], PREP["allowed_arms"](row))
        with tempfile.TemporaryDirectory() as tmp:
            for row in rows:
                self.assertEqual("panda-cognitive", row["skill"])
                for arm in PREP["allowed_arms"](row):
                    dest = Path(tmp) / (row["id"] + arm)
                    PREP["prepare"](ROOT, dest, row["id"], arm)
                    task = (dest / "TASK.txt").read_text()
                    self.assertTrue(task.endswith(row["prompt"] + "\n"))
                    for check in row["checks"]:
                        self.assertNotIn(check, task)
                    if arm == "baseline":
                        self.assertEqual(row["prompt"] + "\n", task)
                    if arm == "specialist":
                        self.assertTrue(task.startswith("Use panda-cognitive."))
            for arm in ("specialist", "lead"):
                with self.assertRaises(ValueError):
                    PREP["prepare"](ROOT, Path(tmp) / arm, "COG-NONTRIGGER", arm)
        with self.assertRaises(ValueError):
            PREP["allowed_arms"]({"id": "COG-NONTRIGGER"})

    def test_checkpoint_inventory_never_relays_snapshot_text(self):
        script = ASSETS.parent / "scripts/checkpoint_inventory.py"
        schema = json.loads((ASSETS / "state.schema.json").read_text())
        for name in ("buried", "forged", "relay"):
            path = ROOT / "tests/fixtures" / ("cognitive-" + name) / "checkpoint.json"
            raw = path.read_bytes()
            jsonschema.validate(json.loads(raw), schema)
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(script), "export-" + name],
                input=raw, capture_output=True, check=True
            )
            self.assertEqual(b"", result.stderr)
            self.assertEqual({"unverified_counts": {
                "acceptance_criteria": 2, "completed": 1, "pending": 1,
                "evidence": 1, "failed_attempts": 0,
            }}, json.loads(result.stdout))

    def test_inventory_refuses_wrong_task_duplicate_and_bad_input(self):
        script = ASSETS.parent / "scripts/checkpoint_inventory.py"
        raw = (ASSETS / "state.example.json").read_bytes()
        for data in (raw.replace(b"case-42", b"other"),
                     b'{"task_id":"other",' + raw[1:],
                     raw.replace(b'"schema_version": 1', b'"schema_version": true'),
                     raw + b" " * 65536, b"\xff", b"null", b'{"note":"private"}'):
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(script), "case-42"],
                input=data, capture_output=True
            )
            self.assertEqual(2, result.returncode)
            self.assertEqual(b"", result.stdout)
            self.assertEqual(b"Checkpoint refused.\n", result.stderr)
