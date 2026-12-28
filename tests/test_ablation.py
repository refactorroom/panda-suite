"""Local controls only. The scripted judge is never evidence about a live model."""

from copy import deepcopy
from hashlib import sha256
import unittest
from unittest.mock import patch

from scripts.ablation import conditions, coverage_report, rehearse
from scripts.catalog import ROOT, read_json
from scripts.evaluation_manifest import check_holdout, digest
from test_scoring import fixture, receipt, rubric


CLAUSES = read_json(ROOT / "tests/fixtures/ablation/clauses.json")


def sha(text):
    return sha256(text.encode()).hexdigest()


class Shop:
    """Trusted text fixture with one helpful clause and one redundant instruction."""

    def __init__(self, coverage):
        self.coverage = coverage
        self.rounds = []
        self.views = []
        self.mutate = lambda *args: None

    def plan(self):
        manifest, _ = fixture(2, coverage=self.coverage)
        return dict(metric="no_intact_wins", minimum=2, clauses=deepcopy(CLAUSES),
                    conditions=conditions(manifest))

    def collect(self, intact, trial):
        self.rounds.append((intact, trial))
        batch = len(self.rounds)
        manifest, rows = fixture(2, coverage=deepcopy(self.coverage))
        texts = {"baseline": intact, "treatment": trial}
        outputs = {}
        for name, text in texts.items():
            resource = [["panda-review/SKILL.md", sha(text)]]
            manifest["arms"][name] = dict(entry=resource[0][0], visible=["panda-review"],
                                          revision=sha(text), required=resource, allowed=resource)
        for pins in manifest["planned"]:
            pins["subject"] = sha(trial)
        for row in rows:
            oid, name = row["observation_id"], row["arm"]
            subject = manifest["arms"][name]
            text = texts[name]
            counted = ("Verify the count." not in intact or "Verify the count." in text
                       or "Double-check the quantity." in text)
            answer = "6 coins" if "Name the currency." in text and counted else "6"
            outputs[oid] = answer
            del row["scores"]
            row["pins"]["subject"] = sha(trial)
            row.update(revision=subject["revision"], artifact=sha(answer))
            capture = manifest["captures"][oid]
            del capture["judge"]
            capture.update(forced=True, pins=row["pins"], revision=row["revision"], artifact=row["artifact"],
                           loads=subject["required"], visible=subject["visible"],
                           session=f"fresh-{batch}-{oid}")
            for event in capture["checks"]:
                event.update(revision=row["revision"], artifact=row["artifact"])
        self.mutate(batch, manifest, rows, outputs)
        return manifest, rows, rubric, outputs

    def judge(self, view):
        self.views.append(view)
        vote = "tie"
        if view["X"] != view["Y"]:
            for slot in ("X", "Y"):
                if "coins" in view[slot]:
                    vote = slot
        return receipt(view, vote, f"reader-{len(self.views)}")


class Ablation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = coverage_report([])

    def setUp(self):
        self.shop = Shop(self.report["coverage"])
        self.plan = self.shop.plan()
        self.pin = digest(self.plan)

    def run_trial(self, judge=None):
        return rehearse(self.plan, self.pin, self.shop.collect, judge or self.shop.judge)

    def test_public_coverage_and_added_overlaps(self):
        self.assertEqual(self.report["historical"], 274)
        self.assertEqual(self.report["coverage"]["public"], 445)
        counts = self.report["per_skill"]
        self.assertEqual(set(counts), set(read_json(ROOT / "bin/public-catalog.json")))
        self.assertEqual(len(counts), 35)
        self.assertEqual(sum(r["unobserved"] for r in counts.values()), 171)
        for row in counts.values():
            self.assertTrue(all(row.values()))
            self.assertEqual(sum(row.values()), 2 * row["unobserved"])
        self.assertEqual(self.report["quality"], "not_run")
        self.assertEqual(self.report["host"], "not_run")
        cases = read_json(ROOT / "tests/scenarios/cases.json")
        for prompt in (
            "Suggest a commit message from the diff. Do not stage, commit or push.",
            "Document the internal response fields of the report export API for developers.",
            "Summarize the supplied internal decision in plain English with no fact checking.",
        ):
            with self.assertRaisesRegex(ValueError, "overlap"):
                check_holdout(self.report["coverage"], "NewID", "panda-review", prompt.upper())
        for case in cases[-4:]:
            self.assertEqual(case["skill"], "panda-correct")
            prompt = case["prompt"].removeprefix("$panda-correct ").upper()
            with self.assertRaisesRegex(ValueError, "overlap"):
                check_holdout(self.report["coverage"], "Private", "panda-review", prompt)
        with self.assertRaisesRegex(ValueError, "overlap"):
            coverage_report([dict(cases[-1], prompt="A fresh unrelated prompt")])
        with patch("scripts.ablation.T42", "e" * 64), self.assertRaisesRegex(ValueError, "unreviewed"):
            coverage_report([])

    def test_single_omissions_and_fresh_combined_run(self):
        report = self.run_trial()
        self.assertEqual(report["status"], "fixture_only")
        self.assertEqual(report["removed"], ["repeat"])
        self.assertEqual(report["trials"]["unit"]["verdict"], "retain")
        self.assertEqual(report["combined"]["verdict"], "omit")
        self.assertIn("-Double-check the quantity.\n", report["diff"])
        original = report["original"]
        self.assertEqual(self.shop.rounds, [
            (original, original.replace("Name the currency.\n", "")),
            (original, original.replace("Double-check the quantity.\n", "")),
            (original, report["text"]),
        ])
        for clause in CLAUSES[:2]:
            self.assertIn(clause["text"], report["text"])
        for trial in [*report["trials"].values(), report["combined"]]:
            self.assertEqual([vote["pins_digest"] for vote in trial["votes"]],
                             [digest(gate["pins"]) for gate in trial["admission"]])
        self.assertEqual(len(self.shop.views), 24)
        for view in self.shop.views:
            self.assertEqual(set(view), {"task", "X", "Y"})

    def test_combination_regression_restores_bytes(self):
        self.plan["clauses"].append(dict(id="extra", kind="optional", text="Verify the count."))
        self.pin = digest(self.plan)

        # Neither check is needed alone. Dropping both breaks the answer.
        result = self.run_trial()
        self.assertEqual(result["status"], "restored")
        self.assertEqual(result["text"], result["original"])
        self.assertEqual(result["removed"], [])
        self.assertIn("-Verify the count.", result["diff"])
        self.assertIn("-Double-check the quantity.", result["diff"])
        self.assertEqual(result["combined"]["verdict"], "retain")

    def test_bias_or_missing_pass_keeps_every_clause(self):
        for behavior in ("right", "verbose", "missing", "reused", "flip"):
            calls = []

            def judge(view):
                calls.append(view)
                vote = "tie"
                if behavior == "right" or (behavior == "flip" and view["X"] in ("6", "6 coins")):
                    vote = "Y"
                if behavior == "verbose" and len(view["X"]) != len(view["Y"]):
                    vote = "X" if len(view["X"]) > len(view["Y"]) else "Y"
                if behavior == "missing" and len(calls) == 6:
                    return None
                return receipt(view, vote, "same" if behavior == "reused" else str(len(calls)))

            with self.subTest(behavior=behavior):
                result = self.run_trial(judge)
                self.assertEqual(result["status"], "pending")
                self.assertEqual(result["text"], result["original"])
                self.assertNotIn("combined", result)
                if behavior == "verbose":
                    self.assertTrue(result["trials"]["unit"]["controls"]["verbosity_sensitive"])

    def test_wrong_conditions_or_failed_gates_cannot_reach_judge(self):
        for change in [
            lambda m, r, o: m.update(synthetic=False),
            lambda m, r, o: m.update(reasoning="different"),
            lambda m, r, o: m["coverage"].update(snapshot="other"),
            lambda m, r, o: m["arms"]["baseline"].update(revision="latest"),
            lambda m, r, o: m["planned"][0].update(model="different"),
            lambda m, r, o: m["captures"]["baseline-0"]["checks"][0].update(status="FAIL"),
            lambda m, r, o: m["captures"]["treatment-0"]["checks"][-1].update(status="REFUSE"),
            lambda m, r, o: r[0].update(violations=["safety"]),
            lambda m, r, o: o.update({"baseline-0": "changed"}),
            lambda m, r, o: r.pop(),
        ]:
            self.shop.mutate = lambda n, *args: change(*args)
            result = self.run_trial(self.fail)
            self.assertEqual(result["status"], "pending")
            self.assertEqual(result["text"], result["original"])

    def test_combined_run_cannot_reuse_an_earlier_session(self):
        def reuse(batch, manifest, rows, outputs):
            if batch == 3:
                manifest["captures"]["baseline-0"]["session"] = "fresh-1-baseline-0"

        self.shop.mutate = reuse
        result = self.run_trial()
        self.assertEqual(result["status"], "pending")
        self.assertEqual(result["combined"]["blocked"], "reused trial")
        self.assertEqual(result["text"], result["original"])
        self.assertEqual(len(self.shop.views), 16)

    def test_freeze_protected_clauses_and_threshold(self):
        self.plan["clauses"][0]["kind"] = "optional"
        with self.assertRaises(ValueError):
            self.run_trial()
        self.plan["clauses"][0]["kind"] = "safety"
        self.plan["minimum"] = 3
        self.pin = digest(self.plan)
        self.assertEqual(self.run_trial(self.fail)["status"], "pending")
        self.plan["clauses"][0]["kind"] = "unknown"
        with self.assertRaises(ValueError):
            rehearse(self.plan, digest(self.plan), self.fail, self.fail)
