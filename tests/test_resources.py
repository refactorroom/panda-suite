import json
import shutil
import tempfile
import unittest

from scripts.resources import ROOT, check


class Resources(unittest.TestCase):
    def test_graph(self):
        self.assertEqual(check(), [])
        with tempfile.TemporaryDirectory() as tmp:
            root = ROOT.__class__(tmp)
            for name in ("contracts", "skills"):
                shutil.copytree(ROOT / name, root / name)
            path = root / "contracts/resources.json"
            data = json.loads(path.read_text())
            data["panda-plan"]["loads"]["references/planning.md"] = {"SKILL.md": "retry"}
            path.write_text(json.dumps(data))
            folder = root / "skills/panda-plan"
            (folder / "references/orphan.md").touch()
            (folder / "references/principles.md").write_text("[bad](planning.md#missing)")
            errors = str(check(root))
            for error in ("cycle", "orphan", "stale", "broken anchor"):
                self.assertIn(error, errors)

    def test_nested_copies_and_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = ROOT.__class__(tmp).resolve()
            for name in ("contracts", "skills"):
                shutil.copytree(ROOT / name, root / name)
            target = root / "skills/panda-lead/references/_principles/edge.md"
            target.write_text("stale")
            self.assertIn("stale", str(check(root)))
            self.assertFalse(check(root, write=True))
            expected = (root / "contracts/_principles/edge.md").read_bytes()
            self.assertEqual(target.read_bytes(), expected)
            outside = root / "outside"
            outside.mkdir()
            alias = outside / "sentinel"
            alias.write_text("untouched")
            target.unlink()
            target.hardlink_to(alias)
            self.assertFalse(check(root, write=True))
            self.assertEqual(alias.read_text(), "untouched")
            self.assertEqual(target.read_bytes(), expected)
            shutil.rmtree(target.parent)
            target.parent.symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                check(root, write=True)
            self.assertEqual(list(outside.iterdir()), [alias])
            self.assertEqual(alias.read_text(), "untouched")
            target.parent.unlink()
            source = root / "contracts/_principles/edge.md"
            source.rename(outside / "edge.md")
            source.symlink_to(outside / "edge.md")
            with self.assertRaises(ValueError):
                check(root, write=True)
