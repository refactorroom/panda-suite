import copy
import tempfile
import unittest
from pathlib import Path

from scripts.release_version import ROOT, compare, digest, previous, qualify, snapshot


class VersionPolicy(unittest.TestCase):
    def test_same_count_is_not_compatibility(self):
        old = previous()
        self.assertEqual(compare(old), "unchanged")
        self.assertEqual(len(old["modes"]), 31)
        self.assertEqual(old["modes"]["panda-lead"], "hybrid")
        for mutation in ["add", "remove", "replace", "member", "extends", "mode", "digest"]:
            with self.subTest(mutation=mutation):
                new = copy.deepcopy(old)
                modes = new["modes"]
                if mutation in ("remove", "replace"):
                    del modes["panda-plan"]
                if mutation in ("add", "replace"):
                    modes["panda-design"] = "hybrid"
                if mutation == "member":
                    new["profiles"]["core"]["members"][0] = "panda-craft"
                if mutation == "extends":
                    new["profiles"]["architect"]["extends"] = ["security"]
                if mutation == "mode":
                    modes["panda-lead"] = "user-only"
                if mutation == "digest":
                    new["inventory_sha256"] = "0" * 64
                with self.assertRaisesRegex(ValueError, "unchanged version"):
                    compare(new)

    def test_development_and_approval_are_separate(self):
        old = previous()
        current = snapshot(ROOT, "a" * 40)
        self.assertEqual(len(current["modes"]), 35)
        with self.assertRaisesRegex(ValueError, "unchanged version"):
            compare(dict(current, version=old["version"]))
        with self.assertRaisesRegex(ValueError, "regressed"):
            compare(dict(current, version="2.1.9"))
        with self.assertRaisesRegex(ValueError, "rebuild"):
            qualify(ROOT, old, None)
        candidate = dict(current, version="2.3.0")
        self.assertEqual(compare(candidate), "breaking")
        notes = ROOT / "docs/v2.3.0.md"
        approval = dict(version="2.3.0", commit=candidate["commit"],
                        compatibility="breaking", notes_sha256=digest(notes))
        for decision in (None, {}, dict(approval, compatibility="compatible"),
                         dict(approval, version="2.3.1"), dict(approval, commit="b" * 40),
                         dict(approval, notes_sha256="c" * 64)):
            with self.assertRaisesRegex(ValueError, "decision"):
                qualify(ROOT, candidate, decision)
        self.assertEqual(qualify(ROOT, candidate, approval), notes)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "missing migration"):
                qualify(root, candidate, approval)
            path = root / "docs/v2.3.0.md"
            path.parent.mkdir()
            text = notes.read_text()
            for broken in (text.split("## TH")[0], text.replace("TH · v2.3.0", "TH · v2.2.0"),
                           text.replace("$panda-lead", "Lead"), text.replace("$panda-review", "")):
                path.write_text(broken)
                with self.assertRaisesRegex(ValueError, "migration"):
                    qualify(root, candidate, dict(approval, notes_sha256=digest(path)))
