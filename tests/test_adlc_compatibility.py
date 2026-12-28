"""Exercise isolated installation without dispatching an agent or editing user config."""
import runpy
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
install = runpy.run_path(str(ROOT / "scripts/install-skills.py"))["install"]


class Standalone(unittest.TestCase):
    def test_S05_local_policy_references(self):
        for role, ref in (("lead", "adlc"), ("craft", "adlc"),
                          ("execute", "failure-recovery"), ("plan", "execution-handoff"),
                          ("debugger", "chat-handoff"), ("cognitive", "state")):
            name = "panda-" + role
            with self.subTest(role=role), tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp) / "skills"
                install(ROOT, dest, [name])
                self.assertEqual(list(dest.iterdir()), [dest / name])
                path = Path("references") / (ref + ".md")
                entry = (dest / name / "SKILL.md").read_text()
                self.assertIn(str(path), entry)
                self.assertEqual((dest / name / path).read_bytes(),
                                 (ROOT / "skills" / name / path).read_bytes())

    def test_S05_missing_capability_blocks_active_gate(self):
        rules = (ROOT / "skills/panda-craft/references/adlc.md").read_text()
        self.assertRegex(" ".join(rules.split()), "required capability is missing.*block its gate")

    def test_explicit_owner_stops_in_installed_instructions(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "skills"
            install(ROOT, dest, ["panda-lead", "panda-craft"])
            def text(name, file="SKILL.md"):
                return " ".join((dest / ("panda-" + name) / file).read_text().split())

            self.assertIn("Never infer Lead", text("lead"))
            self.assertIn("Stop for explicit selection", text("lead"))
            self.assertIn("explicit panda-craft quality review", text("lead", "references/adlc.md"))
            self.assertIn("No Lead relay", text("craft", "references/adlc.md"))
            self.assertIn("Stop for explicit panda-release selection", text("craft", "references/adlc.md"))
            self.assertIn("Never nest owners", text("craft"))
