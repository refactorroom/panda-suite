import tempfile
import unittest
from pathlib import Path

from scripts.profile_suite import ROOT, compare, expand, observations, report


class Profile(unittest.TestCase):
    def test_profile(self):
        r = report()
        self.assertEqual(r, report())
        self.assertNotIn("panda-craft", r["chains"]["expanded"]["skills"])
        self.assertIn("panda-impact", report("core")["chains"]["expanded"]["missing"])
        self.assertEqual(expand(["A", "A"], {}, ["A"]), (["A"], []))
        with self.assertRaises(ValueError):
            expand(["A"], {"A": ["A"]}, ["A"])
        with self.assertRaises(ValueError):
            compare(r, dict(r, estimator="other"))

    def test_log(self):
        row = next(observations(ROOT / "tests/fixtures/profile/host.jsonl"))
        self.assertEqual(row["wall_ms"], 0)
        self.assertIsNone(row["input_tokens"])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "log"
            p.write_text('{"run_id":"x","output_tokens":-1}')
            with self.assertRaisesRegex(ValueError, "log:1"):
                list(observations(p))
