import shutil
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from scripts.catalog import OWNERS
from scripts.codex_guard import ROOT, clean_turn
from scripts.routing_codex import inspect_turn, fingerprint


class Switch(unittest.TestCase):
    def test_fresh_profile_follows_exact_current_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp).resolve()
            skills = repo / ".agents/skills"
            shutil.copytree(ROOT / "skills", skills)
            target = skills / "panda-clean/SKILL.md"
            pick = dict(type="skill", name="panda-clean", path=str(target))
            text = dict(type="text", text="handoff: $panda-clean", text_elements=[])
            for inputs, selected in [([text], None), ([pick, text], "panda-clean"), ([text], None)]:
                with clean_turn(repo, sys.executable, inputs) as (home, bound):
                    config = tomllib.loads((home / "config.toml").read_text())
                    rules = config["permissions"]["panda"]["filesystem"]
                    denied = {p for p, access in rules.items() if access == "deny"}
                    self.assertEqual(denied, {str(skills / name) for name in OWNERS - {selected}})
                    self.assertEqual(str(target.parent) in rules, selected is None)
                    self.assertEqual(bound, inputs)
                    self.assertIsNot(bound[0], inputs[0])
                    self.assertFalse(config["features"]["omit_skill_descriptions"])
                self.assertFalse(home.exists())
            for bad in (
                [], [pick, pick], [dict(pick, path=str(repo / "SKILL.md"))],
                [dict(pick, name="panda-release")], [dict(pick, type="mention")],
                [dict(pick, path=str(target.parent) + "/./SKILL.md")],
            ):
                with self.assertRaises(ValueError):
                    with clean_turn(repo, sys.executable, bad):
                        self.fail("ambiguous input accepted")

    def test_description_receipt_is_not_selection(self):
        root = ROOT / "skills"
        name = "panda-write"
        body = (root / name / "SKILL.md").read_bytes()
        for label in ("", "Draft developer docs ", "Something else "):
            text = f"<skills_instructions>\n- {name}: {label}(file: r1/{name}/SKILL.md)"
            item = dict(type="message", role="developer", content=[dict(text=text)])
            event = {"method": "rawResponseItem/completed",
                     "params": dict(threadId="t", turnId="u", item=item)}
            row = inspect_turn([event], thread="t", turn="u", root=root,
                               inventory={name: fingerprint(body)},
                               descriptions={name: "Draft developer docs"})
            self.assertEqual(row["context"], [name])
            self.assertEqual(row["described"], [name] if label.startswith("Draft") else [])
            self.assertEqual(row["primary"], "unknown")
