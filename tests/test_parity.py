import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.check_manifest_parity import ROOT, parity


class Parity(unittest.TestCase):
    def test_mutations(self):
        self.assertFalse(parity())
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for p in [".claude-plugin", ".agents", "docs", "skills", "contracts", "bin", "site"]:
                shutil.copytree(ROOT / p, root / p)
            for p in [
                "package.json",
                "profiles.json",
                "SOURCE_NOTICES.md",
                "README.md",
                "README.th.md",
                "plugin.json",
            ]:
                shutil.copy(ROOT / p, root / p)
            (root / "bin/public-catalog.json").write_text("{}")
            self.assertTrue(parity(root))
            self.assertFalse(parity(root, True))
            path = root / "plugin.json"
            original = path.read_text()
            for change in [
                dict(version="0.0.0"),
                dict(invocation_mode="hybrid"),
                dict(license="MIT"),
            ]:
                path.write_text(json.dumps(dict(json.loads(original), **change)))
                self.assertTrue(parity(root))
            self.assertFalse(parity(root, True))
            before = path.read_bytes()
            self.assertFalse(parity(root, True))
            self.assertEqual(before, path.read_bytes())
            (root / "docs/invocation-matrix.md").write_text("missing")
            self.assertTrue(parity(root))
