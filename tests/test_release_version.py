import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.release_version import ROOT, compare, digest, previous, qualify, snapshot


class VersionPolicy(unittest.TestCase):
    def test_same_count_is_not_compatibility(self):
        old = previous()
        self.assertEqual(compare(old), "unchanged")
        self.assertEqual(len(old["modes"]), 35)
        self.assertEqual(old["modes"]["panda-lead"], "user-only")
        for mutation in ["add", "remove", "replace", "member", "extends", "mode", "digest"]:
            with self.subTest(mutation=mutation):
                new = copy.deepcopy(old)
                modes = new["modes"]
                if mutation in ("remove", "replace"):
                    del modes["panda-plan"]
                if mutation in ("add", "replace"):
                    modes["panda-invented"] = "hybrid"
                if mutation == "member":
                    new["profiles"]["core"]["members"][0] = "panda-craft"
                if mutation == "extends":
                    new["profiles"]["architect"]["extends"] = ["security"]
                if mutation == "mode":
                    modes["panda-lead"] = "hybrid"
                if mutation == "digest":
                    new["inventory_sha256"] = "0" * 64
                with self.assertRaisesRegex(ValueError, "unchanged version"):
                    compare(new)

    def test_previous_release_and_legacy_transition(self):
        old = previous()
        self.assertEqual(old["version"], "2.3.0")
        legacy = previous("2.2.0")
        self.assertEqual(len(legacy["modes"]), 31)
        self.assertEqual(legacy["modes"]["panda-lead"], "hybrid")
        self.assertEqual(compare(old, baseline="2.2.0"), "breaking")
        self.assertEqual(compare(dict(old, version="2.4.0")), "compatible")
        for mutation in ("member", "profile", "mode", "remove"):
            with self.subTest(mutation=mutation):
                new = dict(copy.deepcopy(old), version="2.4.0")
                if mutation == "member":
                    new["profiles"]["core"]["members"].pop()
                if mutation == "profile":
                    del new["profiles"]["security"]
                if mutation == "mode":
                    new["modes"]["panda-lead"] = "hybrid"
                if mutation == "remove":
                    del new["modes"]["panda-plan"]
                self.assertEqual(compare(new), "breaking")
        with tempfile.TemporaryDirectory() as tmp:
            fixtures = Path(tmp)
            for version in ("2.2.0", "2.3.0"):
                path = fixtures / f"v{version}.json"
                path.write_bytes((ROOT / "tests/fixtures/releases" / path.name).read_bytes() + b" ")
                with patch("scripts.release_version.FIXTURES", fixtures), self.assertRaisesRegex(
                    ValueError, "prior release snapshot mismatch"
                ):
                    previous(version)

    def test_development_and_approval_are_separate(self):
        old = previous()
        current = snapshot(ROOT, "a" * 40)
        self.assertEqual(len(current["modes"]), 35)
        with self.assertRaisesRegex(ValueError, "unchanged version"):
            compare(dict(current, inventory_sha256="0" * 64, version=old["version"]))
        with self.assertRaisesRegex(ValueError, "regressed"):
            compare(dict(current, version="2.1.9"))
        with self.assertRaisesRegex(ValueError, "rebuild"):
            qualify(ROOT, old, None)
        candidate = dict(current, version="2.4.0")
        self.assertEqual(compare(candidate), "compatible")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "missing migration"):
                qualify(root, candidate, None)
            path = root / "docs/v2.4.0.md"
            path.parent.mkdir()
            text = ("## EN · v2.4.0\nUpgrade from v2.3.0. $panda-lead $panda-review\n"
                    "## TH · v2.4.0\nอัปเกรดจาก v2.3.0 $panda-lead $panda-review\n")
            path.write_text(text)
            approval = dict(version="2.4.0", commit=candidate["commit"],
                            compatibility="compatible", notes_sha256=digest(path))
            for decision in (None, {}, dict(approval, compatibility="breaking"),
                             dict(approval, version="2.4.1"), dict(approval, commit="b" * 40),
                             dict(approval, notes_sha256="c" * 64)):
                with self.assertRaisesRegex(ValueError, "decision"):
                    qualify(root, candidate, decision)
            self.assertEqual(qualify(root, candidate, approval), path)
            for broken in (text.split("## TH")[0], text.replace("TH · v2.4.0", "TH · v2.3.0"),
                           text.replace("$panda-lead", "Lead"), text.replace("$panda-review", ""),
                           text.replace("v2.3.0", "v2.2.0", 1), text.replace("จาก v2.3.0", "จาก v2.2.0")):
                path.write_text(broken)
                with self.assertRaisesRegex(ValueError, "migration"):
                    qualify(root, candidate, dict(approval, notes_sha256=digest(path)))
