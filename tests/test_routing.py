import unittest

from scripts.catalog import ROOT, matrix, read_json, resolve_catalog


class Routing(unittest.TestCase):
    def test_modes(self):
        cat = resolve_catalog()
        self.assertEqual(matrix(cat), (ROOT / "docs/invocation-matrix.md").read_text())
        self.assertEqual(
            {n for n, e in cat.items() if e["metadata"]["invocation_mode"] == "user-only"},
            {"panda-" + n for n in ["clean", "craft", "release", "red", "setup"]},
        )
        self.assertEqual(cat["panda-git"]["metadata"]["invocation_mode"], "hybrid")
        plan = (ROOT / "skills/panda-plan/SKILL.md").read_text()
        self.assertIn("Load Craft only on explicit invocation", plan)
        rows = {x["id"]: x for x in read_json(ROOT / "tests/scenarios/cases.json")}
        self.assertIn("without implicitly loading Craft", str(rows["PLAN-TRANSFER"]))
        self.assertTrue({"PLAN-ALONE", "PLAN-CRAFT-EXPLICIT", "GIT-INSPECTION"} <= rows.keys())
