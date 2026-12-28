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
            for p in [
                ".claude-plugin",
                ".agents",
                "docs",
                "skills",
                "contracts",
                "bin",
                "site",
            ]:
                shutil.copytree(ROOT / p, root / p)
            for p in [
                "package.json",
                "profiles.json",
                "SOURCE_NOTICES.md",
                "LICENSE",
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
            for name in ("plugin.json", ".claude-plugin/plugin.json",
                         ".agents/plugins/marketplace.json", ".claude-plugin/marketplace.json"):
                file = root / name
                saved = file.read_bytes()
                item = json.loads(saved)
                if "marketplace" in name:
                    item["plugins"][0]["version"] = "2.3.0"
                else:
                    item["selfUpdate"] = True
                file.write_text(json.dumps(item))
                self.assertTrue(parity(root, True), name)
                file.write_bytes(saved)
            package = root / "package.json"
            saved = package.read_bytes()
            for mapping in ({}, {"panda-suite": "bin/missing.js"}):
                package.write_text(json.dumps(dict(json.loads(saved), bin=mapping)))
                self.assertIn("missing or invalid npm command", parity(root, True))
            package.write_bytes(saved)
            cli = root / "bin/panda-suite.js"
            mode = cli.stat().st_mode
            cli.chmod(0o644)
            self.assertIn("missing or invalid npm command", parity(root, True))
            cli.chmod(mode)
            index = root / "bin/release-index.json"
            index.write_text("{}")
            self.assertIn("bin/release-index.json: stale generated projection", parity(root))
            self.assertFalse(parity(root, True))
            (root / "docs/invocation-matrix.md").write_text("missing")
            self.assertTrue(parity(root))
            from scripts.package_inventory import write_inventory

            target = root / "bin/skill-inventory.json"
            saved = target.read_bytes()
            (root / "skills/panda-clean/agents/openai.yaml").write_text("policy: null")
            with self.assertRaisesRegex(ValueError, "allow_implicit_invocation"):
                write_inventory(root)
            self.assertEqual(target.read_bytes(), saved)

    def test_policy_types_and_denials(self):
        from scripts.catalog import resolve_catalog
        from scripts.check_manifest_parity import policy_errors

        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            catalog = resolve_catalog()
            name = "panda-clean"
            file = directory / "skills" / name / "agents/openai.yaml"
            file.parent.mkdir(parents=True)
            policy = "policy:\n  allow_implicit_invocation: "
            for value in (
                "null",
                '"false"',
                "0",
                "true",
                "[",
                "false\n  allow_implicit_invocation: true",
                "true\n  allow_implicit_invocation: false",
                "false\npolicy: {}",
            ):
                file.write_text(policy + value)
                self.assertIn(
                    "policy.allow_implicit_invocation",
                    policy_errors(directory, {name: catalog[name]})[0],
                )
            file.write_text(policy + "false")
            self.assertFalse(policy_errors(directory, {name: catalog[name]}))
            self.assertTrue(policy_errors(directory, {name: catalog["panda-plan"]}))
            file.rename(file.with_suffix(".original"))
            file.symlink_to(file.with_suffix(".original"))
            self.assertIn("symlink", policy_errors(directory, {name: catalog[name]})[0])
