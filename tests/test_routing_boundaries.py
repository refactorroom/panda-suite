import unittest

from scripts.catalog import ROOT, read_json, resolve_catalog


class Boundaries(unittest.TestCase):
    def test_documented_eligible_count(self):
        entries = read_json(ROOT / "bin/public-catalog.json")
        count = sum(entry["mode"] != "user-only" for entry in entries.values())
        for path, phrase in {
            "README.md": f"{count} eligible skills",
            "README.th.md": f"เลือกได้อัตโนมัติ {count} ทักษะ",
            "docs/usage.md": f"other {count} skills",
        }.items():
            with self.subTest(path=path):
                self.assertIn(phrase, (ROOT / path).read_text())

    def test_public_guidance(self):
        entries = resolve_catalog()
        public = read_json(ROOT / "bin/public-catalog.json")
        self.assertEqual(set(entries), set(public))
        for suffix, terms in {
            "execute": ["approved", "preflight", "panda-plan"],
            "plan": ["ordered tasks", "panda-execute"],
            "test": ["regression", "root cause"],
            "review": ["diff", "findings"],
            "learn": ["walkthrough", "panda-write"],
            "write": ["developer", "panda-manual"],
            "lead": ["handoffs", "panda-craft"],
        }.items():
            n = "panda-" + suffix
            with self.subTest(name=n):
                self.assertEqual(public[n]["trigger"], entries[n]["description"])
                for term in terms:
                    self.assertIn(term, public[n]["trigger"].lower())

    def test_incidental_clean_and_specialist_boundaries(self):
        clean = (ROOT / "skills/panda-clean/SKILL.md").read_text().split("## Choose")[0]
        for phrase in ("current user", "explicitly", "stop", "preview", "handoff"):
            self.assertIn(phrase, clean.lower())
        entries = resolve_catalog()
        for suffix, terms in {
            "execute": ("approved", "preflight", "read-only", "panda-plan"),
            "impact": ("consumers", "compatibility", "implementation"),
            "write": ("developer", "examples", "panda-manual"),
        }.items():
            with self.subTest(name=suffix):
                trigger = entries["panda-" + suffix]["description"].lower()
                for term in terms:
                    self.assertIn(term, trigger)
