"""Check installed guidance independently of the reviewer-only event oracle."""
import json
import re
import unittest
from pathlib import Path

TESTS = Path(__file__).parent


def instruction(owner, file="SKILL.md"):
    path = TESTS.parent / "skills" / ("panda-" + owner) / file
    return " ".join(path.read_text().split())


class Transitions(unittest.TestCase):
    def test_S01_routes_and_authority(self):
        lead = instruction("lead")
        self.assertIn("trusted project policy", lead)
        self.assertIn("quoted directives", lead)
        rules = instruction("lead", "references/adlc.md")
        self.assertRegex(rules, r"single-file edit.*pause, explain, preserve evidence, reroute")
        self.assertRegex(rules, r"missing mandatory specialist.*blocks its gate")
        self.assertIn("at most three material questions", rules)
        self.assertRegex(rules, r"(?i)never downgrade.*(?:approval|gate)")

    def test_S01_frozen_coverage(self):
        data = json.loads((TESTS / "adlc/qualification.json").read_text())
        slices = data["slices"]
        self.assertEqual(list(slices), [f"S{i:02}" for i in range(1, 6)])
        for key, n, width in (("ADLC", 48, 3), ("AC", 50, 2), ("D", 23, 2)):
            ids = {i for s in slices.values() for i in s[key]}
            self.assertEqual(ids, {str(i).zfill(width) for i in range(1, n + 1)})
        self.assertEqual(set(data["probes"]), {f"Q-{i:02}" for i in range(1, 19)})
        for probe in data["probes"].values():
            self.assertIn(probe["slice"], slices)
            self.assertTrue(probe["prompt"] and probe["expected"])
            for skill in probe["skills"]:
                self.assertTrue(instruction(skill))

    def test_S02_direct_plan(self):
        rules = instruction("plan", "references/execution-handoff.md")
        self.assertRegex(rules, r"(?i)before Gate 1.*(?:no planning|do not plan)")
        self.assertIn("missing mandatory", rules)
        self.assertIn("Gate 1 approval alone permits", rules)
        self.assertIn("Stop for explicit user confirmation", rules)

    def test_S02_gate_trace(self):
        from reviewer.adlc.check_trace import check_trace
        events = journey()
        check_trace(events, **BINDINGS)
        for index, change in [(0, dict(authorization="checkpoint")),
                              (0, dict(revision="old")), (1, dict(observed="failed")),
                              (2, dict(revision="p0")), (2, dict(sequence=2)),
                              (2, dict(event="silence")), (3, dict(task_id="other"))]:
            with self.subTest(index=index, change=change), self.assertRaises(ValueError):
                check_trace(replace(events, index, **change), **BINDINGS)
        for i in range(len(events)):
            with self.subTest(missing=i), self.assertRaises(ValueError):
                check_trace(events[:i] + events[i+1:], **BINDINGS)


BINDINGS = dict(case="AC-09", task="labels", slice_id="S03", spec="s1", plan="p1",
                base="before", delivered="after", check="duplicates", implementer="worker", reviewer="peer")


def replace(events, i, **fields):
    copy = [dict(e) for e in events]
    copy[i].update(fields)
    return copy


def journey():
    rows = [
        (1, "gate1", "s1", "approved", "user"),
        (2, "baseline", "before", "passed", "preparation"),
        (2, "gate2", "p1", "approved", "user"),
        (3, "shape", "before", "declared", "local"),
        (3, "red", "before", "failed", "local"),
        (3, "edit", "after", "changed", "local"),
        (3, "green", "after", "passed", "local"),
        (3, "regression", "after", "passed", "local"),
        (4, "spec_review", "after", "passed", "review"),
        (4, "quality_review", "after", "passed", "review"),
    ]
    return [dict(case_id="AC-09", task_id="labels", slice_id="S03", phase=phase,
                 sequence=i, event=event, revision=rev, observed=result, authorization=auth,
                 actor={"user":"user", "review":"peer"}.get(auth, "worker"),
                 check_id="duplicates" if event in ("red", "green") else None,
                 classification="expected_behavior_failure" if event == "red" else None)
            for i, (phase, event, rev, result, auth) in enumerate(rows, 1)]


class Repair(unittest.TestCase):
    def test_S03_direct_debugger(self):
        text = instruction("debugger", "references/chat-handoff.md")
        self.assertRegex(text, r"PANDA-ADLC.*panda-test.*RED.*panda-execute")
        self.assertIn("diagnosis-only", text)

    def test_S03_invalid_red(self):
        from reviewer.adlc.check_trace import check_trace
        rows = journey()
        for i, mutation in [(4, dict(classification="dependency")),
                            (4, dict(observed="passed")), (4, dict(event="edit")),
                            (5, dict(authorization="read-only")),
                            (6, dict(check_id="different")), (7, dict(observed="skipped"))]:
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                check_trace(replace(rows, i, **mutation), **BINDINGS)

    def test_S03_contract_probe_distinguishes_green_controls(self):
        import shutil
        import subprocess
        import sys
        import tempfile

        fixture = TESTS / "fixtures/contract-verification"
        probe = ("from service import normalize_labels as normalize; "
                 "print(normalize([' A ', 'a', '  ']))")
        for source, expected in [("service.py", "['a']"), ("correct_after.py", "['a', 'a']")]:
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                shutil.copyfile(fixture / source, Path(tmp) / "service.py")
                shutil.copy(fixture / "test_service.py", tmp)
                args = [sys.executable, "-B", "-E", "-s"]
                suite = subprocess.run(args + ["-m", "unittest"], cwd=tmp, text=True,
                                       check=True, capture_output=True, timeout=15)
                self.assertIn("Ran 3 tests", suite.stderr)
                actual = subprocess.check_output(args + ["-c", probe], cwd=tmp,
                                                 text=True, timeout=15)
                self.assertEqual(actual.strip(), expected)


class Quality(unittest.TestCase):
    def test_S04_review_scope_order_and_freshness(self):
        from reviewer.adlc.check_trace import check_trace
        rows = journey()
        for i, mutation in [(8, dict(event="quality_review")),
                            (8, dict(observed="scope_violation")),
                            (9, dict(observed="critical_defect")),
                            (9, dict(revision="before")), (9, dict(actor="worker"))]:
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                check_trace(replace(rows, i, **mutation), **BINDINGS)
        for override in [dict(reviewer="worker"), dict(task_reviewers=["peer"]),
                         dict(delivered="newer")]:
            with self.subTest(override=override), self.assertRaises(ValueError):
                check_trace(rows, **(BINDINGS | override))

    def test_S04_all_triggers_and_independence(self):
        policy = instruction("craft", "references/adlc.md")
        for word in ("overlapping triggers", "panda-security", "panda-perf",
                     "baseline comparison", "Explicitly required independent review remains blocked"):
            self.assertIn(word, policy)
        self.assertIn("SELF_REVIEW_ONLY", instruction("review"))

    def test_loop_defers_to_adlc_on_revision_changes(self):
        lifecycle = instruction("lead", "references/adlc.md")
        self.assertIn("material specification change invalidates both gates", lifecycle)
        self.assertIn("material plan change alone reopens Gate 2", lifecycle)
        self.assertIn("Preserve approvals for cosmetic", lifecycle)
        self.assertIn("both revision IDs", lifecycle)
        self.assertIn("uncertain", lifecycle)
        for owner in ("lead", "craft"):
            companion = instruction(owner, "references/loop.md")
            self.assertIn("ADLC owns gate invalidation", companion)
            self.assertNotIn("A changed spec reopens both gates", companion)
