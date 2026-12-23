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
