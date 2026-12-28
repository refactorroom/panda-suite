import unittest

from scripts.catalog import read_json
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

    def test_bilingual_migration(self):
        version = "2.3.0"
        self.assertEqual(read_json(ROOT / "package.json")["version"], version)
        notes = f"docs/v{version}.md"
        _, en, th = (ROOT / notes).read_text().split("\n## ")
        for lang, guide, section, goal in (
            ("EN", "README.md", en, "review the diff"),
            ("TH", "README.th.md", th, "ช่วยตรวจโค้ด"),
        ):
            with self.subTest(language=lang):
                self.assertTrue(section.startswith(f"{lang} · v{version}\n"))
                readme = (ROOT / guide).read_text()
                self.assertIn("](#v230)", readme)
                self.assertEqual(readme.split("\n## v2.3.0\n")[1].strip(),
                                 section.split("\n", 1)[1].strip())
                self.assertNotIn("](", section)
                for term in ("v2.2.0", "$panda-lead", "$panda-review", "core", "full",
                             "Design", "Examine", "Verify Bootstrap", "Correct",
                             "Codex", "Claude", "--repin", "--dry-run", "rollback",
                             "doctor --adlc", "suggest", ".panda/skills-lock.json"):
                    self.assertIn(term, section)
                    self.assertIn(term, readme)
                self.assertIn(f'suggest "{goal}"', section)
                self.assertIn("update --profile full --dry-run", section)
                self.assertIn("rollback --dry-run", section)
                self.assertNotIn("@latest", section)
