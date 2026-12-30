"""Qualify trusted synthetic controls only. Never run agent submissions here."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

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


class WriterContracts(unittest.TestCase):
    def test_v2_needs_fresh_operational_proof_in_every_copy(self):
        repo = ROOT.parent
        for kind, owners in (("plan-graph", ("plan", "craft", "execute")),
                             ("worker-contract", ("lead", "craft", "execute"))):
            text = (repo / "contracts" / (kind + ".md")).read_text()
            for owner in owners:
                local = repo / f"skills/panda-{owner}/references/{kind}.md"
                self.assertEqual(text, local.read_text())
            for required in ("doctor --probe-validator --json", "operational=ready",
                             "artifacts." + kind.split("-")[0], "includes 2", "serial",
                             "fresh", "failure", "digest"):
                self.assertIn(required, text, kind)
