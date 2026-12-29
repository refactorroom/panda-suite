import shutil
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from scripts.codex_guard import ROOT, profile


class Guard(unittest.TestCase):
    def test_canonical_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp).resolve()
            skills = repo / ".agents/skills"
            shutil.copytree(
                ROOT / "skills", skills, ignore=shutil.ignore_patterns("__pycache__")
            )
            doc = tomllib.loads(profile(repo, sys.executable))
            self.assertEqual(doc["default_permissions"], "panda")
            rules = doc["permissions"]["panda"]
            self.assertFalse(rules["network"]["enabled"])
            fs = rules["filesystem"]
            self.assertEqual(
                {p for p, a in fs.items() if a == "read"},
                {":minimal", ":project_roots", str(Path(sys.executable).resolve())},
            )
            self.assertEqual(
                {Path(p).name for p, a in fs.items() if a == "deny"},
                {
                    "panda-clean",
                    "panda-correct",
                    "panda-examine",
                    "panda-verify-bootstrap",
                    "panda-setup",
                    "panda-craft",
                    "panda-lead",
                    "panda-release",
                    "panda-red",
                },
            )
            self.assertNotIn("write", fs.values())
            selected = tomllib.loads(
                profile(repo, sys.executable, selected="panda-clean")
            )
            self.assertEqual(
                selected["permissions"]["panda"]["filesystem"],
                {k: v for k, v in fs.items() if k != str(skills / "panda-clean")},
            )
            self.assertEqual(doc, tomllib.loads(profile(repo, sys.executable)))
            for name in ("", "clean", "panda-execute", "panda-suite:panda-clean"):
                with self.assertRaisesRegex(ValueError, "unknown protected selector"):
                    profile(repo, sys.executable, selected=name)
            target = skills / "panda-clean/SKILL.md"
            target.write_text("modified")
            with self.assertRaisesRegex(ValueError, "digest drift"):
                profile(repo, sys.executable)
            target.unlink()
            target.symlink_to(ROOT / "skills/panda-clean/SKILL.md")
            with self.assertRaisesRegex(ValueError, "symlinked"):
                profile(repo, sys.executable)
