import tempfile
import unittest
from pathlib import Path

from scripts.catalog import ROOT, digest
from scripts.routing_identity import Identity, resolve_identity


class Origins(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.inventory = {}
        for key, selector, source in [
            ("local", "panda-execute", "standalone"),
            ("external", "execute", "external"),
            ("plugin", "panda-suite:panda-execute", "plugin"),
        ]:
            name = selector.split(":")[-1]
            path = self.root / key / name / "SKILL.md"
            path.parent.mkdir(parents=True)
            sample = ROOT / (
                "tests/fixtures/routing-identities/execute.md"
                if key == "external"
                else "skills/panda-execute/SKILL.md"
            )
            path.write_bytes(sample.read_bytes())
            identity = Identity(name, selector, source, key, "user", digest(path))
            self.inventory[identity] = path.parents[1]
            setattr(self, key, identity)

    def entry(self, x):
        return {
            "name": x.selector,
            "scope": x.scope,
            "enabled": True,
            "path": str(self.inventory[x] / x.name / "SKILL.md"),
        }

    def test_exact(self):
        for item in self.inventory:
            self.assertEqual(
                resolve_identity(self.entry(item), self.inventory, item).status,
                "verified",
            )
        for other in (self.external, self.plugin):
            self.assertEqual(
                resolve_identity(self.entry(other), self.inventory, self.local).status,
                "competing",
            )

    def test_shadow(self):
        import shutil
        from dataclasses import replace

        x = replace(self.local, origin="shadow")
        self.inventory[x] = self.root / "shadow"
        shutil.copytree(self.inventory[self.local], self.inventory[x])
        self.assertEqual(
            resolve_identity(self.entry(self.local), self.inventory, self.local).status,
            "ambiguous",
        )

    def test_unavailable(self):
        x = self.local
        entry = self.entry(x)
        for change in [
            {"enabled": False},
            {"scope": "system"},
            {"name": "execute"},
            {"path": "/unknown"},
        ]:
            self.assertEqual(
                resolve_identity(entry | change, self.inventory, x).status,
                "unavailable",
            )
        path = Path(entry["path"])
        path.write_text("drift")
        self.assertEqual(
            resolve_identity(entry, self.inventory, x).diagnostic, "stale_digest"
        )
        path.unlink()
        self.assertEqual(
            resolve_identity(entry, self.inventory, x).status, "unavailable"
        )
        path.symlink_to(self.entry(self.plugin)["path"])
        self.assertEqual(
            resolve_identity(entry, self.inventory, x).status, "unavailable"
        )
