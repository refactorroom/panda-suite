import contextlib
import io
import unittest

from scripts.check_budgets import check, estimate, measure


class Budgets(unittest.TestCase):
    def test_units(self):
        self.assertEqual(estimate("ไทย\r\n"), 1)
        self.assertEqual(estimate("ไทย\n!"), 2)
        self.assertEqual(measure(), measure())
        row = dict(
            discovery=160,
            body=1900,
            cap=1900,
            resources={"text": 2500},
            largest=2500,
            single=4560,
            worst=4560,
        )
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(check({"sample": row}))
            for k in ("body", "discovery"):
                self.assertTrue(check({"sample": dict(row, **{k: row[k] + 1})}))
            self.assertTrue(check({"sample": dict(row, resources={"text": 2501})}))

    def test_independent_rule_segments(self):
        from scripts.resources import ROOT
        rows = measure()
        for owner in ("panda-lead", "panda-craft", "panda-setup"):
            row = rows[owner]
            sizes = {k: v for k, v in row["resources"].items() if k.startswith("references/_principles/")}
            self.assertEqual(len(sizes), 8)
            for path, cost in sizes.items():
                self.assertEqual(cost, estimate((ROOT / "skills" / owner / path).read_text()))
            self.assertEqual(row["worst"], row["discovery"] + row["body"] + sum(row["resources"].values()))
