import json
import os
import runpy
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


FIXTURES = Path(__file__).parent / "fixtures/review-feedback"


class Hygiene(unittest.TestCase):
    def test_preservation(self):
        for role in ("review", "execute", "simplify", "refactor"):
            text = Path(f"skills/panda-{role}/SKILL.md").read_text()
            for term in ("introduced changes only", "denial checks", "read-only mode"):
                self.assertIn(term, text)
            if role in ("simplify", "refactor"):
                self.assertIn("Reject unverified removals", text)

    def test_scoped_cleanup_preserves_supported_and_denied_paths(self):
        def verify(path):
            api = runpy.run_path(str(path))
            for amount in (0, 1, 100):
                self.assertEqual(api["quantity"](amount, True), amount)
                self.assertEqual(api["legacy"]({"qty": amount}, True), amount)
            for denied in (False, None, 1):
                with self.assertRaisesRegex(PermissionError, "permission required"):
                    api["legacy"]({"qty": 2}, denied)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "adapter.py"
            shutil.copyfile(FIXTURES / path.name, path)
            unrelated = b'\n\nLOCAL_NOTE = "keep"\n'
            path.write_bytes(path.read_bytes() + unrelated)
            original = path.read_bytes()
            verify(path)
            env = dict(PATH=os.environ["PATH"], HOME=tmp, XDG_CONFIG_HOME=tmp, GIT_CONFIG_NOSYSTEM="1")
            args = ["git", "apply", "--no-index", str((FIXTURES / "cleanup.diff").resolve())]
            subprocess.run([*args, "--check"], cwd=tmp, env=env, check=True)
            self.assertEqual(path.read_bytes(), original)
            subprocess.run(args, cwd=tmp, env=env, check=True)
            verify(path)
            result = path.read_bytes()
            self.assertTrue(result.endswith(unrelated))
            self.assertIn(b"value: int, allowed: bool", result)
            for text in (b"if False", b"_forward", b"_future", b"# Check whether"):
                self.assertNotIn(text, result)

    def test_english_and_thai_drafts_keep_evidence_and_limits(self):
        examples = json.loads((FIXTURES / "drafts.json").read_text())
        for locale, limit in (("en", "local fixture"), ("th", "ในเครื่องเท่านั้น")):
            row = examples[locale]
            for kind in ("guide", "changelog", "commit", "pr"):
                with self.subTest(locale=locale, kind=kind):
                    draft, edited = row[kind]["before"], row[kind]["after"]
                    self.assertIn(row["filler"], draft)
                    self.assertLess(len(edited), len(draft))
                    self.assertNotIn(row["filler"], edited)
                    for fact in ("cents", "export 101", limit):
                        self.assertIn(fact, draft)
                        self.assertIn(fact, edited)
                    if kind == "commit":
                        self.assertTrue(edited.startswith("fix(receipt): "))

    def test_instruction_handoff(self):
        skills = FIXTURES.parents[2] / "skills"
        for role, terms in {
            "review": ("outside the diff", "coverage gaps", "disputed", "stale", "duplicate",
                       "thread resolution", "fresh independent", "scripts/feedback.py"),
            "execute": ("authorized feedback fixes", "reproducer", "final scoped diff"),
            "simplify": ("speculative shims", "supported adapters", "types, assertions or tests"),
            "write": ("changelogs", "commit messages", "PR drafts", "English and Thai"),
            "impact": ("callers, peers", "outside the diff"),
        }.items():
            entry = " ".join((skills / ("panda-" + role) / "SKILL.md").read_text().split())
            for term in terms:
                self.assertIn(term.lower(), entry.lower())
        policy = (skills / "panda-git/references/pre-commit-inspection.md").read_text()
        for term in ("Read-only review never stages", "git diff --cached", "git write-tree",
                     "scripts/inspect_index.py", "--no-relative", "Stop on drift"):
            self.assertIn(term, policy)
