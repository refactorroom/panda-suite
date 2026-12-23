import unittest
from pathlib import Path


class Hygiene(unittest.TestCase):
    def test_preservation(self):
        for role in ("review", "execute", "simplify", "refactor"):
            text = Path(f"skills/panda-{role}/SKILL.md").read_text()
            for term in ("introduced changes only", "denial checks", "read-only mode"):
                self.assertIn(term, text)
            if role in ("simplify", "refactor"):
                self.assertIn("Reject unverified removals", text)
