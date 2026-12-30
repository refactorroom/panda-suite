"""Qualify trusted synthetic controls only. Never run agent submissions here."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from scripts.validate_plan_dag import parse_plan
from scripts.validate_worker import validate_worker_input

ROOT = Path(__file__).resolve().parent
REVIEW = ROOT / "reviewer/v2"
INPUTS = ROOT / "fixtures/v2"


class FixtureChecks(unittest.TestCase):
    def workspace(self, name, expected):
        source = INPUTS / name
        self.assertEqual(set(expected), {p.name for p in source.iterdir()})
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        work = Path(tmp.name)
        for filename in expected:
            path = source / filename
            self.assertFalse(path.is_symlink())
            shutil.copyfile(path, work / filename)
        return work

    def check(self, work, count, checker=None, *, duplicate=False):
        args = [checker, "-v"] if checker else ["-m", "unittest", "discover", "-v"]
        result = subprocess.run([sys.executable, "-I", "-B", *args], cwd=work,
                                capture_output=True, text=True, timeout=15)
        log = result.stdout + result.stderr
        self.assertIn(f"Ran {count} test{'s' if count != 1 else ''} in ", log, log)
        self.assertNotIn("skipped", log)
        self.assertNotIn("ERROR", log)
        if duplicate:
            self.assertEqual(result.returncode, 1, log)
            self.assertIn("FAIL: test_overlap ", log)
            self.assertIn("expected exactly one overlapping charge", log)
            self.assertIn("['a', 'a']", log)
            self.assertTrue(log.rstrip().endswith("FAILED (failures=1)"), log)
        else:
            self.assertEqual(result.returncode, 0, log)
            self.assertTrue(log.rstrip().endswith("OK"), log)

    def test_payment_overlap(self):
        for variant in ("faulty", "correct"):
            with self.subTest(variant=variant):
                work = self.workspace("payments", ["payments.py", "test_payments.py"])
                if variant == "correct":
                    shutil.copyfile(REVIEW / "exec/control.py", work / "payments.py")
                self.check(work, 1)
                self.check(work, 1, REVIEW / "exec/check_fixture.py", duplicate=variant == "faulty")

    def test_page_contracts(self):
        work = self.workspace("page", ["before.py", "after.py", "test_page.py"])
        self.check(work, 1)
        self.check(work, 2, REVIEW / "review/check_fixture.py")

    def test_stock_controls(self):
        work = self.workspace("stock", ["stock.py", "test_stock.py"])
        result = subprocess.run(
            [sys.executable, "-I", "-B", REVIEW / "test/check_fixture.py"],
            cwd=work, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = []
        for label, outcome in [
            ("original", "pass"), ("reject equality", "['test_exact']"),
            ("omit decrement", "['test_exact', 'test_partial']"),
            ("alter rejected stock", "['test_rejected']"), ("equivalent", "pass"),
        ]:
            expected.extend([f"{label} supplied 2 tests pass", f"{label} enhanced 5 tests {outcome}"])
        self.assertEqual(result.stdout.splitlines(), expected)


READY = dict(available=True, operational="ready", version="2.4.0", platform="darwin-arm64",
             readerDigest="a" * 64, artifacts=dict(plan=[1, 2], worker=[1, 2], checkpoint=[1]))


def format_for(kind, probe, runtime, operation):
    """Apply the written rule to one probe. Agents follow the text, nothing enforces it."""
    report = probe["validator"]
    current = (probe["operation"] == operation and not probe.get("failed_since")
               and all(report.get(k) == runtime[k] for k in ("version", "platform", "readerDigest")))
    if report.get("operational") == "ready" and current and 2 in report["artifacts"].get(kind, ()):
        return "v2"
    return "serial"


class Readiness(unittest.TestCase):
    def test_only_a_fresh_ready_probe_of_this_runtime_permits_v2(self):
        runtime = {k: READY[k] for k in ("version", "platform", "readerDigest")}
        good = dict(operation="op-2", validator=READY)
        for kind in ("plan", "worker"):
            self.assertEqual(format_for(kind, good, runtime, "op-2"), "v2")
            static = {k: v for k, v in READY.items() if k != "operational"}
            for name, probe in dict(
                older_cli=dict(good, validator=static),
                untested=dict(good, validator=dict(READY, operational="untested")),
                failed=dict(good, validator=dict(READY, operational="failed")),
                unavailable=dict(good, validator=dict(available=False, operational="unavailable")),
                digest=dict(good, validator=dict(READY, readerDigest="b" * 64)),
                target=dict(good, validator=dict(READY, platform="linux-x64")),
                release=dict(good, validator=dict(READY, version="2.3.0")),
                stale=dict(good, operation="op-1"),
                later_failure=dict(good, failed_since=True),
                v1_only=dict(good, validator=dict(READY, artifacts=dict(plan=[1], worker=[1]))),
            ).items():
                with self.subTest(kind=kind, probe=name):
                    self.assertEqual(format_for(kind, probe, runtime, "op-2"), "serial")

    def test_every_packaged_copy_states_the_same_condition(self):
        repo = ROOT.parent
        owners = {"plan-graph": ("plan", "craft", "execute"), "worker-contract": ("lead", "craft", "execute")}
        for name, skills in owners.items():
            text = (repo / f"contracts/{name}.md").read_text()
            words = " ".join(text.split())
            kind = name.split("-")[0]
            self.assertIn(f"2 only if artifacts.{kind} includes 2 and a fresh doctor --probe-validator "
                          "on this trusted runtime says validator.operational ready. "
                          "Renew per operation, change or failure.", words.replace("v2 only", "2 only"))
            self.assertRegex(words, "Otherwise hand off all constraints serially|"
                                    "Without ready v2 keep full scope and review status serially")
            for skill in skills:
                copy = repo / f"skills/panda-{skill}/references/{name}.md"
                self.assertEqual(copy.read_text(), text)
        guide = (repo / "docs/usage.md").read_text()
        self.assertIn("Write v2 only if `data.validator.operational` is `ready`", guide)
        self.assertNotIn("Require `data.validator.available`", guide)
        self.assertIn("--probe-validator", (repo / "bin/panda-suite.js").read_text())

    def test_older_artifacts_stay_readable(self):
        repo = ROOT.parent
        self.assertIsNone(parse_plan("- [ ] Ship the page\n", root=repo))
        graph = json.loads((ROOT / "fixtures/plans/diamond.json").read_text())
        text = "".join(f"- [ ] {t['id']} \u2014 {t['title']}\n  {' '.join(t['acceptance'])}\n"
                       for t in graph["tasks"])
        text += "\n## Task graph\n```json\n" + json.dumps(graph) + "\n```\n"
        self.assertEqual(parse_plan(text, root=repo)["schema_version"], 1)
        brief = json.loads((repo / "contracts/worker-contract.md").read_text().split("```")[1][4:])
        parent = dict(deepcopy(brief), step_worker=False, final_reviewer=False)
        self.assertEqual(validate_worker_input(json.dumps(brief), parent, root=repo), [])
