"""Replay the two standalone product examples and the existing settlement path."""

import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

from scripts.catalog import ROOT, read_json


FIXTURE = ROOT / "tests/fixtures/product-decisions/checkout.json"
BRAINSTORM = "panda-brainstorm"
REQUIREMENTS = "panda-requirements"


class ProductDecisions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.case = read_json(FIXTURE)
        self.brief = self.case["comparison"]
        self.handoff = self.case["handoff"]
        self.plan = self.handoff["plan"]
        self.events = self.case["observation"]

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        install = runpy.run_path(str(ROOT / "scripts/install-skills.py"))["install"]
        cls.folders = {}
        for name in (BRAINSTORM, REQUIREMENTS):
            dest = Path(tmp.name) / name
            install(ROOT, dest, [name])
            cls.folders[name] = dest / name
        cls.priority = cls.folders[BRAINSTORM] / "scripts/priority.py"
        cls.conversion = cls.folders[REQUIREMENTS] / "scripts/conversion.py"
        cls.compare = staticmethod(runpy.run_path(str(cls.priority))["compare"])
        cls.evaluate = staticmethod(runpy.run_path(str(cls.conversion))["evaluate"])

    def test_installed_product_triggers_and_direct_fix(self):
        catalog = read_json(ROOT / "bin/skill-contract.json")
        for name, trigger, page, short in (
            (BRAINSTORM, "product prioritization", "choices", "small reversible choice"),
            (REQUIREMENTS, "product outcome decisions", "acceptance", "clear small change"),
        ):
            folder = self.folders[name]
            self.assertEqual(list(folder.parent.iterdir()), [folder])
            entry = (folder / "SKILL.md").read_text()
            self.assertIn(short, entry)
            edges = [e for e in catalog["edges"] if e["from"] == name
                     and e["kind"] == "read" and "product-" in e["to"]]
            self.assertEqual(len(edges), 1)
            edge = edges[0]
            self.assertIn(edge["trigger"], entry)
            self.assertEqual(edge["source"], "SKILL.md")
            self.assertEqual(edge["to"], f"references/product-{page}.md")
            self.assertTrue(edge["trigger"].startswith(f"Only for {trigger} read "))
            self.assertEqual(entry.count(edge["to"]), 1)
            # Exercise the declared read rule separately from host selection.
            for intent in ("direct typo fix", trigger):
                pages = [(folder / e["to"]).read_text() for e in edges
                         if e["trigger"].startswith(f"Only for {intent} read ")]
                if intent != trigger:
                    self.assertEqual(pages, [])
                else:
                    self.assertIn(f"# Product {page}", pages[0])

    def test_capacity_flip_selects_the_reduced_slice(self):
        original = self.compare(self.brief)
        self.assertEqual(original["ranked"], [
            ["address-book"], ["address-hint"], ["delivery-date"], ["no-change"]])
        after = dict(self.brief, capacity_days=self.case["capacity_after_leave"])
        revised = self.compare(after)
        self.assertEqual(revised["proposed"], [self.handoff["choice"]])
        self.assertEqual(revised["blocked"], {"address-book": ["8 engineer-days exceed 3"]})
        self.assertEqual(revised["ranked"], original["ranked"][1:])
        self.assertEqual(self.compare(dict(after, capacity_days=0))["proposed"], ["no-change"])

    def test_risk_confidence_dependencies_and_ties(self):
        row = self.brief["options"]["address-book"]
        for key, value, reason in (("risk", "high", "reduce risk"),
                                   ("confidence", "low", "validate estimate"),
                                   ("dependencies", ["consent"], "waiting for consent")):
            with self.subTest(key=key):
                before = row[key]
                row[key] = value
                self.assertEqual(self.compare(self.brief)["blocked"]["address-book"], [reason])
                row[key] = before
        row["delay"] = 10
        self.assertEqual(self.compare(self.brief)["proposed"], ["address-book"])
        row["value"] = 54
        self.assertEqual(self.compare(self.brief)["proposed"], ["address-book", "address-hint"])
        row["value"], row["delay"] = 99, 8
        self.assertEqual(self.compare(self.brief)["proposed"], ["address-hint"])

    def test_missing_inputs_cannot_become_estimates(self):
        row = self.brief["options"]["address-book"]
        for field in list(row):
            with self.subTest(field=field):
                value = row.pop(field)
                result = self.compare(self.brief)
                self.assertEqual(result["proposed"], [])
                self.assertIn(field, result["unknown"]["address-book"])
                self.assertNotIn(["address-book"], result["ranked"])
                row[field] = value
        row["effort_days"] = [9, 3]
        self.assertIn("effort_days", self.compare(self.brief)["unknown"]["address-book"])

    def test_conversion_threshold_and_guardrail(self):
        self.assertEqual(self.plan["baseline_bps"], 4000)
        self.assertEqual(self.plan["target_bps"], 4500)
        for paid, duplicates, expected in ((89, 0, "stop"), (90, 0, "ship"),
                                           (90, 1, "stop"), (110, 1, "stop")):
            observation = dict(self.events, converted=paid, duplicate_charges=duplicates)
            result = self.evaluate(self.plan, observation)
            self.assertEqual(result["result"], expected)
            if duplicates:
                self.assertIn("guardrail", result["reason"])

    def test_verified_guardrail_breach_survives_missing_conversion_inputs(self):
        breached = dict(self.events, duplicate_charges=1, complete=False, converted=None)
        for key in self.plan:
            with self.subTest(missing=key):
                plan = self.plan.copy()
                del plan[key]
                outcome = self.evaluate(plan, breached)
                if key in ("source", "window", "cohort", "max_duplicate_charges"):
                    self.assertEqual(outcome["result"], "unknown")
                else:
                    self.assertEqual(outcome["result"], "stop")
                    self.assertIn("guardrail", outcome["reason"])
        for field in ("source", "window", "cohort"):
            self.assertEqual(self.evaluate(self.plan, dict(breached, **{field: "other"}))["result"],
                             "unknown")

    def test_unknown_telemetry_and_missing_measurement_terms(self):
        for key in self.plan:
            plan = self.plan.copy()
            del plan[key]
            self.assertIn(key, self.evaluate(plan, self.events)["probe"])
        for edit in ({"eligible": 0, "converted": 0}, {"complete": False}, {"converted": None},
                     {"eligible": -1}, {"converted": 201}, {"window": "another week"},
                     {"cohort": "all visitors"}, {"source": "unverified"}, {"eligible": True},
                     {"duplicate_charges": None}):
            with self.subTest(edit=edit):
                result = self.evaluate(self.plan, dict(self.events, **edit))
                self.assertEqual(result["result"], "unknown")
                self.assertTrue(result["probe"])
        self.assertEqual(self.evaluate(self.plan, {})["result"], "unknown")

    def test_standalone_calculations_do_not_write_or_grant_approval(self):
        for script, data, expect in (
            (self.priority, None, {"proposed": []}),
            (self.conversion, [], {"result": "unknown"}),
            (self.priority, self.brief, {"proposed": ["address-book"]}),
            (self.conversion, dict(plan=self.plan, observation=self.events), {"result": "ship"}),
        ):
            output = subprocess.check_output([sys.executable, "-I", str(script)], cwd=self.root,
                                             input=json.dumps(data), text=True)
            result = json.loads(output)
            self.assertEqual({k: result[k] for k in expect}, expect)
            self.assertNotIn("approved", result)
            self.assertEqual(list(self.root.iterdir()), [])

    def test_approved_decision_is_reused_and_pending_changes_preserve_it(self):
        settle = runpy.run_path(str(ROOT / "skills/panda-plan/scripts/domain_memory.py"))["settle"]
        h = self.handoff
        record = dict(kind="adr", slug="guest-address-hint", context=h["source"],
                      decision=f'{h["id"]} {h["choice"]} — {h["scope"]}',
                      rejected=", ".join(h["exclusions"]),
                      consequences=h["rule"] + " " + json.dumps(h["plan"], sort_keys=True))
        preview = settle(self.root, record)
        key = preview["preimage"]
        for grants in ({}, {"accepted": True}, {"write": key}):
            self.assertEqual(settle(self.root, record, **grants)["status"], "pending")
            self.assertEqual(list(self.root.iterdir()), [])
        saved = settle(self.root, record, accepted=True, write=key)
        self.assertEqual(saved["status"], "written")
        path = self.root / saved["path"]
        before = path.read_bytes()
        for field in (h["id"], h["scope"], *h["exclusions"], self.plan["owner"], h["rule"]):
            self.assertIn(field, before.decode())
        self.assertEqual(settle(self.root, record, accepted=True, write=key)["status"], "unchanged")
        replacement = dict(record, slug="address-book", supersedes="0001", decision="Save addresses.")
        self.assertEqual(settle(self.root, replacement)["status"], "pending")
        with self.assertRaisesRegex(ValueError, "stale preview"):
            settle(self.root, replacement, accepted=True, write=key)
        self.assertEqual(list(path.parent.iterdir()), [path])
        self.assertEqual(path.read_bytes(), before)
