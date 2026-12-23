import unittest

from scripts.catalog import ROOT, read_json


class Design(unittest.TestCase):
    def test_design_contracts(self):
        for role in ("plan", "spec", "brainstorm", "impact", "requirements"):
            text = (ROOT / f"skills/panda-{role}/SKILL.md").read_text()
            self.assertIn("path:line", text)
            if role in ("requirements", "brainstorm"):
                self.assertIn("1–3 independent", text)
                self.assertIn("numbered overrides", text)
        terms = read_json(ROOT / "tests/fixtures/design/terms.json")
        self.assertEqual([r["context"] for r in terms if r.get("avoid") == "request"], ["sales"])
        for name, rule in [
            ("glossary", "within the applicable context"),
            ("adr", "trivial rename"),
            ("spike", "Stop on timeout"),
        ]:
            self.assertIn(rule, (ROOT / f"contracts/{name}.md").read_text())
