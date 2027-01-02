import copy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import release_version
from scripts.release_version import ROOT, compare, digest, previous, qualify, snapshot


def notes(root, version, prior, warning=""):
    """Synthetic bilingual notes. T20 owns the real guide."""
    path = root / f"docs/v{version}.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(f"# Upgrade from v{prior} · notes\n\n## EN · v{version}\n\nFrom v{prior}. {warning}\n\n"
                    f"## TH · v{version}\n\nอัปเกรดจาก v{prior} {warning}\n")
    return path


class Predecessor(unittest.TestCase):
    """Synthetic 2.4.0 candidates against the verified v2.3.0 snapshot."""

    def setUp(self):
        self.old = previous()
        self.new = dict(snapshot(ROOT, "a" * 40), version="2.4.0")

    def test_unchanged_selection_is_compatible(self):
        self.assertEqual((self.old["version"], self.old["commit"]),
                         ("2.3.0", "77c9d9ca827e0a73e4d05503602c7ceb149f0d6e"))
        self.assertEqual(len(self.old["modes"]), 35)
        self.assertEqual(self.old["modes"]["panda-lead"], "user-only")
        self.assertEqual(sum(m == "user-only" for m in self.old["modes"].values()), 9)
        self.assertEqual(self.new["modes"], self.old["modes"])
        self.assertEqual(self.new["profiles"], self.old["profiles"])
        self.assertEqual(compare(self.new), "compatible")
        # The same candidate is breaking only against the release before Lead changed.
        self.assertEqual(compare(self.new, previous("2.2.0")), "breaking")

    def test_lost_or_changed_entry_points_are_breaking(self):
        def edit(change):
            new = copy.deepcopy(self.new)
            change(new)
            return compare(new)

        for change in (
            lambda n: n["modes"].pop("panda-design"),
            lambda n: n["modes"].update({"panda-plan": "user-only"}),
            lambda n: n["modes"].update({"panda-lead": "hybrid"}),
            lambda n: n["profiles"].pop("security"),
            lambda n: n["profiles"]["core"]["members"].remove("panda-lead"),
            lambda n: n["profiles"]["full"]["extends"].remove("security"),
        ):
            self.assertEqual(edit(change), "breaking")
        self.assertEqual(edit(lambda n: n["modes"].update({"panda-new": "hybrid"})), "compatible")

    def test_versions_and_rebuilds(self):
        for version in ("2.2.9", "2.2.0", "1.99.0"):
            with self.assertRaisesRegex(ValueError, "regressed"):
                compare(dict(self.new, version=version))
        with self.assertRaisesRegex(ValueError, "unchanged version"):
            compare(dict(self.old, inventory_sha256="0" * 64))
        with self.assertRaisesRegex(ValueError, "stable"):
            compare(dict(self.new, version="2.4.0-rc.1"))
        with self.assertRaisesRegex(ValueError, "rebuild"):
            qualify(ROOT, self.old, None)

    def test_altered_or_unknown_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(release_version, "ROOT", Path(tmp)):
            folder = Path(tmp) / "tests/fixtures/releases"
            shutil.copytree(ROOT / "tests/fixtures/releases", folder)
            self.assertEqual(previous(), self.old)
            for version in ("2.2.0", "2.3.0"):
                path = folder / f"v{version}.json"
                path.write_text(path.read_text().replace("hybrid", "user-only", 1))
                with self.assertRaisesRegex(ValueError, "snapshot mismatch"):
                    previous(version)
            with self.assertRaisesRegex(ValueError, "snapshot mismatch"):
                compare(self.new)
        for version in ("2.1.0", "../v2.3.0"):
            with self.assertRaisesRegex(ValueError, "snapshot mismatch"):
                previous(version)

    def test_notes_name_the_actual_predecessor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def decide(path, **changes):
                return qualify(root, self.new, dict(
                    version="2.4.0", commit=self.new["commit"], compatibility="compatible",
                    notes_sha256=digest(path)) | changes)

            path = notes(root, "2.4.0", "2.3.0")
            with self.assertRaisesRegex(ValueError, "stale predecessor.*none"):
                decide(path)
            notes(root, "2.3.0", "2.2.0")
            notes(root, "2.10.0", "2.9.0")
            self.assertEqual(decide(path), path)
            for changes in (dict(compatibility="breaking"), dict(notes_sha256="c" * 64),
                            dict(commit="b" * 40), dict(version="2.3.0")):
                with self.assertRaisesRegex(ValueError, "decision"):
                    decide(path, **changes)
            text = path.read_text()
            for language in ("From v2.3.0", "จาก v2.3.0"):
                path.write_text(text.replace(language, language.replace("v2.3.0", "v2.2.0")))
                with self.assertRaisesRegex(ValueError, "predecessor"):
                    decide(path)
            for title in ("from v2.2.0 ", "from v2.3.01 ", "to v2.3.0 "):
                path.write_text(text.replace("from v2.3.0 ", title, 1))
                with self.assertRaisesRegex(ValueError, "another predecessor"):
                    decide(path)

    def test_next_release_cannot_reuse_this_predecessor(self):
        """Notes copied with the old title would otherwise hide a removal made since v2.4.0."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for version, prior in (("2.3.0", "2.2.0"), ("2.4.0", "2.3.0")):
                notes(root, version, prior)
            for version in ("2.4.1", "2.5.0", "2.10.0"):
                path = notes(root, version, "2.3.0")
                candidate = dict(self.new, version=version)
                approval = dict(version=version, commit=candidate["commit"], compatibility="compatible",
                                notes_sha256=digest(path))
                with self.subTest(version=version), self.assertRaisesRegex(ValueError, "stale.*v2.4.0.*PREVIOUS"):
                    qualify(root, candidate, approval)
                path.unlink()


class VersionPolicy(unittest.TestCase):
    """The frozen 2.2.0 to 2.3.0 transition, including its breaking Lead warning."""

    def test_same_count_is_not_compatibility(self):
        old = previous("2.2.0")
        self.assertEqual(compare(old, old), "unchanged")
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
                    compare(new, old)

    def test_development_and_approval_are_separate(self):
        old = previous("2.2.0")
        # Classify the released 2.3.0 selection, not whatever the checkout holds now.
        current = dict(previous("2.3.0"), commit="a" * 40)
        self.assertEqual(len(current["modes"]), 35)
        with self.assertRaisesRegex(ValueError, "unchanged version"):
            compare(dict(current, version=old["version"]), old)
        with self.assertRaisesRegex(ValueError, "regressed"):
            compare(dict(current, version="2.1.9"), old)
        with self.assertRaisesRegex(ValueError, "rebuild"):
            qualify(ROOT, old, None, old)
        candidate = dict(current, version="2.3.0")
        self.assertEqual(compare(candidate, old), "breaking")
        notes = ROOT / "docs/v2.3.0.md"
        approval = dict(version="2.3.0", commit=candidate["commit"],
                        compatibility="breaking", notes_sha256=digest(notes))
        for decision in (None, {}, dict(approval, compatibility="compatible"),
                         dict(approval, version="2.3.1"), dict(approval, commit="b" * 40),
                         dict(approval, notes_sha256="c" * 64)):
            with self.assertRaisesRegex(ValueError, "decision"):
                qualify(ROOT, candidate, decision, old)
        self.assertEqual(qualify(ROOT, candidate, approval, old), notes)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "missing migration"):
                qualify(root, candidate, approval, old)
            path = root / "docs/v2.3.0.md"
            path.parent.mkdir()
            (path.parent / "v2.2.0.md").touch()
            text = notes.read_text()
            for broken in (text.split("## TH")[0], text.replace("TH · v2.3.0", "TH · v2.2.0"),
                           text.replace("$panda-lead", "Lead"), text.replace("$panda-review", "")):
                path.write_text(broken)
                with self.assertRaisesRegex(ValueError, "migration"):
                    qualify(root, candidate, dict(approval, notes_sha256=digest(path)), old)
