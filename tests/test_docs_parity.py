import unittest

from scripts.check_manifest_parity import ROOT, docs_errors


class Documentation(unittest.TestCase):
    def test_bilingual_flags(self):
        for path in ["README.md", "README.th.md"]:
            text = (ROOT / path).read_text()
            self.assertFalse(docs_errors(path, text))
            for flag in (
                "profiles list",
                "explain panda-plan",
                "doctor --json",
                "validate plan",
                "--root",
                "--yes",
                "--stub",
                "--non-interactive",
                "--profile",
                "--dry-run",
                "rollback",
                "invocation_mode",
            ):
                self.assertTrue(docs_errors(path, text.replace(flag, "missing")))
