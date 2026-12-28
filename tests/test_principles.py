"""Offline checks for the installed trigger index and reviewer decisions."""
import json
import re
import runpy
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.resources import ROOT, check

OWNERS = ("panda-lead", "panda-craft", "panda-setup")
RULES = {"diff", "subtract", "domain", "edge", "behavior", "artifact", "crash", "context"}
INDEX = re.compile(r"^- \[([^\]]+)\]\((references/_principles/([a-z]+)\.md)\)$", re.M)


class Principles(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("contracts", "skills"):
            shutil.copytree(ROOT / name, self.root / name)
        shutil.copy(ROOT / "profiles.json", self.root)
        self.folder = self.root / "skills/panda-lead"
        self.canonical = self.root / "contracts/_principles"

    def test_one_purpose_and_line_limit(self):
        path = self.canonical / "edge.md"
        original = path.read_text()
        for change, error in (
            (original + "\n" * (59 - original.count("\n")), "60 lines"),
            (original + "\nAlso publish the report.\n", "purpose"),
            (original.rstrip() + " Also deploy.\n", "purpose"),
            (original.replace("tier: principle", "tier: principle\nname: public"), "header"),
        ):
            with self.subTest(error=error):
                path.write_text(change)
                self.assertIn(error, str(check(self.root, write=True)))
                self.assertEqual((self.folder / "references/_principles/edge.md").read_text(), original)

    def test_graph_and_entry_controls(self):
        path = self.folder / "SKILL.md"
        original = path.read_text()
        for change, error in (
            (original + "\nAlways open all principles.", "untriggered"),
            (original.replace("Skip routine reads.", ""), "trigger"),
            (original + "\nAlways [read](references/%5Fprinciples/edge.md) first.", "trigger"),
            (INDEX.sub("", original, count=1), "trigger"),
            (original + (self.canonical / "edge.md").read_text(), "duplicated"),
            (original + "\nRead references/_principles/edge.md on every task.", "trigger"),
        ):
            with self.subTest(error=error):
                path.write_text(change)
                self.assertIn(error, str(check(self.root)))
        path.write_text(original)
        peer = self.folder / "references/routes.md"
        peer.write_text(peer.read_text() + "\n[read](_principles/edge.md)")
        self.assertIn("untriggered", str(check(self.root)))
        peer.write_text(peer.read_text().split("\n[read]")[0])
        manifest = self.root / "contracts/resources.json"
        rules = json.loads(manifest.read_text())
        rules["panda-lead"]["loads"]["references/routes.md"] = {
            "references/_principles/edge.md": "always"}
        manifest.write_text(json.dumps(rules))
        self.assertIn("untriggered", str(check(self.root)))

    def test_private_and_portable(self):
        profile = self.root / "profiles.json"
        data = json.loads(profile.read_text())
        data["profiles"]["core"]["members"].append("_principles")
        profile.write_text(json.dumps(data))
        self.assertIn("public", str(check(self.root)))
        self.assertEqual(re.findall(r"^- (P\d) ", (ROOT / "contracts/principles.md").read_text(), re.M),
                         [f"P{i}" for i in range(1, 9)])

    def test_isolated_trigger_and_routine_control(self):
        install = runpy.run_path(str(ROOT / "scripts/install-skills.py"))["install"]
        for owner in OWNERS:
            dest = self.root / owner
            install(ROOT, dest, [owner])
            self.assertEqual(list(dest.iterdir()), [dest / owner])
            entry = (dest / owner / "SKILL.md").read_text()
            if owner in ("panda-lead", "panda-craft"):
                self.assertIn("For contested trade-offs apply [P1–P8]", entry)
            if owner == "panda-lead":
                self.assertIn("Pass a compact [handoff](references/handoff.md) at transitions.", entry)
            rows = INDEX.findall(entry)
            self.assertEqual(len(rows), 8)
            self.assertEqual({r[2] for r in rows}, RULES)
            for trigger, path, name in rows:
                self.assertEqual((dest / owner / path).read_bytes(),
                                 (self.canonical / (name + ".md")).read_bytes())
            # Count reviewer reads separately from installation integrity checks.
            for active, expected in [(set(), []), ({"External input"}, ["edge"]),
                                     ({"Wider diff or wrapper"}, ["diff"])]:
                opened = {}
                for trigger, path, name in rows:
                    if trigger in active:
                        opened[name] = (dest / owner / path).read_text()
                self.assertEqual(list(opened), expected)
                if "edge" in opened:
                    self.assertIn("pure", opened["edge"])
                if "diff" in opened:
                    self.assertIn("smallest cohesive change", opened["diff"])
                    self.assertIn("drop speculative wrappers", opened["diff"])
                    self.assertIn("unless a proven contract mismatch requires an adapter", opened["diff"])
                if not active:
                    self.assertIn("No principle changed a decision.", entry)
