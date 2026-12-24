import copy
import unittest

import yaml

from scripts.ci_summary import ROOT, regressions, report


class CI(unittest.TestCase):
    def test_base(self):
        base = report()
        candidate = copy.deepcopy(base)
        candidate["totals"]["body"] += 1
        self.assertTrue(regressions(candidate, base, {"body": {"limit": 999999}}))
        self.assertFalse(regressions(base, base, {}))
        candidate["estimator"] = "incompatible"
        with self.assertRaises(ValueError):
            regressions(candidate, base, {})

    def test_reviewed_delta(self):
        base = report()
        candidate = copy.deepcopy(base)
        candidate["revision"] = "a" * 64
        candidate["totals"]["body"] += 1
        bound = dict(
            old=base["totals"]["body"],
            limit=candidate["totals"]["body"],
            from_revision=base["revision"],
            to_revision=candidate["revision"],
            reason="one approved change",
            review="fixture",
            trigger="digest change",
        )
        self.assertFalse(regressions(candidate, base, {"body": bound}))
        for field in bound:
            invalid = {k: v for k, v in bound.items() if k != field}
            self.assertTrue(regressions(candidate, base, {"body": invalid}), field)
        candidate["totals"]["body"] += 1
        self.assertTrue(regressions(candidate, base, {"body": bound}))

    def test_distinct_initial_bases(self):
        from scripts.catalog import read_json
        from scripts.ci_summary import initial_limits, select_cohort

        rows = read_json(ROOT / "tests/baselines/v2.0.0.json")
        policy = read_json(ROOT / "tests/baselines/exceptions.json")
        current = read_json(ROOT / "tests/baselines/suite.json")
        for name, count in (("base", 31), ("prior", 30)):
            ref = rows[name]["revision"]
            data = select_cohort(rows, ref)
            self.assertEqual(len(data["base"]["skills"]), count)
            if name == "prior":
                no_prior = dict(policy, other_initial={})
                # The one-time grant predates this working inventory.
                historical = {
                    "revision": "9ce63ac11bf26c53df08432ee14ec40fb03807f3bf2524aaf65b220f46c9d0a1"
                }
                self.assertEqual(initial_limits(no_prior, ref, historical), {})
                with self.assertRaisesRegex(ValueError, "different candidate"):
                    initial_limits(policy, ref, current)
                self.assertTrue(regressions(current, data, policy["initial"], True))
        with self.assertRaisesRegex(ValueError, "initialization required"):
            select_cohort(rows, "0" * 40)

    def test_events(self):
        for name in ("docs", "tests"):
            data = yaml.load(
                (ROOT / f".github/workflows/{name}.yml").read_text(), Loader=yaml.BaseLoader
            )
            self.assertEqual(set(data["on"]["pull_request"]["branches"]), {"main", "dev"})
            if name == "docs":
                for job in [data["jobs"]["deploy"], data["jobs"]["build"]["steps"][-1]]:
                    self.assertIn(
                        "github.event_name == 'push' && github.ref == 'refs/heads/main'", job["if"]
                    )

    def test_shifted_session(self):
        base = report()
        candidate = copy.deepcopy(base)
        candidate["chains"]["fixed"]["session"] += 1
        candidate["totals"]["body"] -= 1
        self.assertIn("fixed increased session", regressions(candidate, base, {}))
