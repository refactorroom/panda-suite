import unittest

from scripts.catalog import ROOT, matrix, read_json, resolve_catalog


class Routing(unittest.TestCase):
    def test_modes(self):
        cat = resolve_catalog()
        self.assertEqual(matrix(cat), (ROOT / "docs/invocation-matrix.md").read_text())
        self.assertEqual(
            {
                n
                for n, e in cat.items()
                if e["metadata"]["invocation_mode"] == "user-only"
            },
            {"panda-" + n for n in ["clean", "correct", "examine", "craft", "lead", "release", "red", "setup", "verify-bootstrap"]},
        )
        self.assertEqual(cat["panda-git"]["metadata"]["invocation_mode"], "hybrid")
        plan = (ROOT / "skills/panda-plan/SKILL.md").read_text()
        self.assertIn("explicitly selected Craft", plan)
        self.assertEqual(sum(e["tier"] == "discipline" for e in cat.values()), 26)
        for entry in cat.values():
            explicit = entry["metadata"]["invocation_mode"] == "user-only"
            self.assertIs(entry["disable-model-invocation"], explicit)
            self.assertEqual(entry["tier"], "orchestrator" if explicit else "discipline")
        rows = {x["id"]: x for x in read_json(ROOT / "tests/scenarios/cases.json")}
        self.assertIn("without implicitly loading Craft", str(rows["PLAN-TRANSFER"]))
        self.assertTrue(
            {"PLAN-ALONE", "PLAN-CRAFT-EXPLICIT", "GIT-INSPECTION"} <= rows.keys()
        )

    def test_protected_policy(self):
        import yaml

        from scripts.catalog import Loader

        for name, entry in resolve_catalog().items():
            if entry["metadata"]["invocation_mode"] == "user-only":
                with self.subTest(name=name):
                    file = ROOT / "skills" / name / "agents/openai.yaml"
                    self.assertTrue(file.is_file(), name)
                    self.assertIs(
                        yaml.load(file.read_text(), Loader)["policy"][
                            "allow_implicit_invocation"
                        ],
                        False,
                    )
