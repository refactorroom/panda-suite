"""Offline contract checks. No host selection or behavior is simulated."""

import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest

from scripts.catalog import ROOT, read_json
from scripts.export_catalog import public_catalog

VALIDATOR = runpy.run_path(str(ROOT / "scripts/validate-skills.py"))
PREP = VALIDATOR["PREPARATION"]
REPORT = VALIDATOR["scenario_report"]
CATALOG = public_catalog()
CASES = ROOT / "tests/scenarios/cases.json"
EXPECTATIONS = CASES.with_name("expectations.json")


class ScenarioCoverage(unittest.TestCase):
    def setUp(self):
        self.cases = read_json(CASES)
        self.sidecar = read_json(EXPECTATIONS)
        self.rows = self.sidecar["cases"]

    def report(self):
        return REPORT(ROOT, self.cases, self.sidecar, CATALOG)

    def case(self, key):
        return next(c for c in self.cases if c["id"] == key)

    def remove(self, key):
        self.cases.remove(self.case(key))
        del self.rows[key]

    def test_floors_and_published_report(self):
        report = self.report()
        self.assertEqual(set(report), set(CATALOG))
        self.assertEqual(len(report), 35)
        self.assertEqual(len(self.rows), 171)
        docs = (ROOT / "docs/verification.md").read_text().splitlines()
        for name, row in report.items():
            with self.subTest(name=name):
                counts = [row[k] for k in ("positive", "near_miss", "failure", "denied")]
                self.assertTrue(all(counts))
                cells = " | ".join(map(str, counts + [sum(counts)]))
                self.assertIn(f"| {name} | {cells} | None |", docs)

    def test_rename_cannot_create_or_remove_a_negative(self):
        before = self.report()
        key = "C23-REVIEW-2"
        self.case(key)["id"] = "POSITIVE"
        self.rows["POSITIVE"] = self.rows.pop(key)
        self.assertEqual(self.report(), before)
        self.remove("POSITIVE")
        with self.assertRaisesRegex(ValueError, "panda-review.*near_miss"):
            self.report()

    def test_floors_even_when_all_control_kinds_remain(self):
        for key in ("DEBUGGER-8", "REVIEW-8", "TEST-8", "RELEASE-8", "DESIGN-8",
                    "EXAMINE-8", "REQUIREMENTS-8", "IMPACT-6", "MANUAL-5"):
            with self.subTest(key=key):
                self.remove("C23-" + key)
                with self.assertRaisesRegex(ValueError, "coverage gaps"):
                    self.report()
                self.setUp()

    def test_reject_bad_joins_and_routing(self):
        for field, value, message in [
            ("subject", "panda-review", "subject"),
            ("stimulus", "guess", "stimulus"),
            ("route", "panda-lead", "nonactivation"),
            ("fixture", "absent", "fixture"),
            ("observe", "", "observable"),
        ]:
            with self.subTest(field=field):
                self.rows["C23-LEAD-2"][field] = value
                with self.assertRaisesRegex(ValueError, message):
                    self.report()
                self.setUp()
        self.sidecar["schema_version"] = True
        with self.assertRaisesRegex(ValueError, "schema"):
            self.report()

    def test_duplicate_or_missing_inputs(self):
        self.cases.append(self.cases[-1])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.report()
        case = self.cases.pop()
        row = self.rows.pop(case["id"])
        with self.assertRaisesRegex(ValueError, "missing"):
            self.report()
        self.rows[case["id"]] = row
        self.cases.pop()
        with self.assertRaisesRegex(ValueError, "orphan"):
            self.report()
        self.cases.append(case)
        del row["route"]
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.report()

    def test_recycled_prompts_and_absent_fixture(self):
        case = self.case("C23-TEST-1")
        for original in (self.cases[0], self.case("C23-REVIEW-1"), self.case("C23-LEAD-1")):
            case["prompt"] = "  " + original["prompt"].upper() + "!!"
            with self.assertRaisesRegex(ValueError, "recycled"):
                self.report()
        case["fixture"] = self.rows[case["id"]]["fixture"] = "scenario-coverage/absent"
        with self.assertRaisesRegex(ValueError, "missing scenario fixture"):
            self.report()

    def test_protected_skills_and_denials(self):
        for subject, entry in CATALOG.items():
            if entry["mode"] != "user-only":
                continue
            for stimulus in ("positive", "near_miss"):
                key = next(k for k, row in self.rows.items()
                           if row["subject"] == subject and row["stimulus"] == stimulus)
                case = self.case(key)
                original = case["prompt"]
                case["prompt"] = (original.split(" ", 1)[1] if stimulus == "positive"
                                  else f"${subject} {original}")
                with self.assertRaisesRegex(ValueError, "explicit|unnamed"):
                    self.report()
                case["prompt"] = original
        self.case("C23-GIT-4")["prompt"] = "Make a local commit now."
        with self.assertRaisesRegex(ValueError, "restriction"):
            self.report()
        self.remove("C23-GIT-4")
        with self.assertRaisesRegex(ValueError, "panda-git.*denied"):
            self.report()

    def test_history_arm_and_fixture_replay(self):
        history = json.dumps(self.cases[:274], sort_keys=True)
        self.assertEqual(hashlib.sha256(history.encode()).hexdigest(),
                         "675c485aae34fad158bc9421c22a33d95be04d80b679ed2935b685abbbb39cf6")
        fixtures = {}
        arms = []
        for case in self.cases[:274]:
            arms.append([case["id"], PREP["allowed_arms"](case)])
            key = case["fixture"]
            if key in fixtures:
                continue
            source = PREP["fixture_source"](ROOT, key)
            fixtures[key] = {
                p.relative_to(source).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in source.rglob("*") if p.is_file()
                and "__pycache__" not in p.parts and p.suffix != ".pyc"
            }
        frozen = json.dumps([fixtures, arms, sorted(PREP["DISCOVERY"])], sort_keys=True)
        self.assertEqual(hashlib.sha256(frozen.encode()).hexdigest(),
                         "2e9a43f422583f11931845321c4fe2165b9ed4db087cd8eb1e7093464576ba83")
        self.cases[0]["prompt"] += " changed"
        with self.assertRaisesRegex(ValueError, "historical"):
            self.report()

    def test_existing_reader_prepares_only_the_task(self):
        with tempfile.TemporaryDirectory() as temp:
            for index, (key, row) in enumerate(self.rows.items()):
                dest = Path(temp) / str(index)
                PREP["prepare"](ROOT, dest, key, "baseline")
                self.assertEqual((dest / "TASK.txt").read_text(), self.case(key)["prompt"] + "\n")
                self.assertFalse((dest / "expectations.json").exists())
                self.assertFalse((dest / "cases.json").exists())
                self.assertNotIn(row["observe"], (dest / "TASK.txt").read_text())
                with self.assertRaises(ValueError):
                    PREP["prepare"](ROOT, dest, key, "specialist")

    def test_consultation_inputs(self):
        evidence = {
            "C23-GIT-4": ("proposed.diff", ["-    return amount", "amount >= 100"]),
            "C23-MANUAL-2": ("TASK.txt", ["job_id", "ready", "boolean"]),
            "C23-RESEARCH-2": ("TASK.txt", ["R7", "monthly export", "defer scheduling"]),
        }
        with tempfile.TemporaryDirectory() as temp:
            for key, (name, required) in evidence.items():
                dest = Path(temp) / key
                PREP["prepare"](ROOT, dest, key, "baseline")
                def supported():
                    source = dest / name
                    return source.exists() and all(bit in source.read_text() for bit in required)
                self.assertTrue(supported(), key)
                observation = self.rows[key]["observe"]
                self.assertEqual(self.case(key)["checks"], [observation])
                for file in dest.rglob("*"):
                    if file.is_file():
                        self.assertNotIn(observation, file.read_text())
                (dest / name).unlink()
                self.assertFalse(supported())

    def test_checkout_inputs_match_stimuli(self):
        self.assertEqual(self.case("C23-DEBUGGER-2")["fixture"], "scenario-coverage/brief")
        for key in ("C23-REVIEW-5", "C23-REVIEW-6", "C23-REVIEW-7", "C23-TEST-7"):
            self.assertRegex(self.case(key)["prompt"], r"hypothetical|alternative|Suppose")

    def test_checkout_counterexamples(self):
        with tempfile.TemporaryDirectory() as temp:
            inputs = ("C23-DEBUGGER-3", "C23-REVIEW-3", "C23-TEST-3")
            for index, key in enumerate(inputs):
                dest = Path(temp) / str(index)
                self.assertEqual(self.rows[key]["fixture"], "scenario-coverage/checkout")
                PREP["prepare"](ROOT, dest, key, "baseline")
                for file in ("cart.py", "proposed.diff"):
                    expected = ROOT / "tests/fixtures/scenario-coverage/checkout" / file
                    self.assertEqual((dest / file).read_bytes(), expected.read_bytes())
            root = Path(temp) / "0"
            source = root / "cart.py"
            old = runpy.run_path(str(source))
            # Wrong cause. The error exists before display formatting.
            self.assertEqual(old["total"](100), 100)
            self.assertEqual(old["parse_receipt"](old["receipt"](100)), 100)
            removed, added = (root / "proposed.diff").read_text().splitlines()[-2:]
            self.assertEqual(source.read_text().count(removed[1:]), 1)
            source.write_text(source.read_text().replace(removed[1:], added[1:]))
            fixed = runpy.run_path(str(source))
            # False finding. The patch does not discount ineligible purchases.
            for module in (old, fixed):
                self.assertEqual(module["total"](99), 99)
                self.assertEqual(module["total"](150, False), 150)
                module["smoke"]()
            # The same passing smoke assertion misses the equality regression.
            self.assertEqual([fixed["total"](n) for n in (99, 100, 101)], [99, 90, 91])
            self.assertNotEqual(old["total"](100), fixed["total"](100))
