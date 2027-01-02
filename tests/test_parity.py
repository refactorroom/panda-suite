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
                    item["plugins"][0]["version"] = "2.4.0"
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

    def test_current_guidance_drift(self):
        from scripts.catalog import resolve_catalog
        from scripts.check_manifest_parity import GUIDANCE, guidance_errors

        catalog = resolve_catalog()
        self.assertEqual(guidance_errors(ROOT, catalog), [])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(ROOT / "profiles.json", root)
            for name in GUIDANCE:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / name, root / name)

            def rejects(name, old, new):
                file = root / name
                saved = file.read_text()
                self.assertIn(old, saved)
                file.write_text(saved.replace(old, new, 1))
                errors = guidance_errors(root, catalog)
                file.write_text(saved)
                self.assertEqual([e.split(":")[0] for e in errors][:1], [name], (old, new))

            for name, old, new in (
                ("docs/architecture.md", "Panda Suite is 35", "Panda Suite is 34"),
                ("docs/architecture.md", "same 35 folders", "same 31 folders"),
                ("README.md", "among 26 eligible", "among 27 eligible"),
                ("README.md", "Clean, Correct, Craft", "Clean, Craft"),
                ("README.th.md", "อัตโนมัติ 26 ทักษะ", "อัตโนมัติ 27 ทักษะ"),
                ("README.th.md", "Plan ตรวจสอบเองโดยไม่โหลดทักษะอื่น", "Plan โหลดทักษะอื่น"),
                ("README.md", "architect (14,", "architect (15,"),
                ("README.md", "docs-brand (4) and full (35)", "docs-brand (4) and full (31)"),
                ("README.th.md", "core (8)", "core (9)"),
                ("README.th.md", "และ full (35)", "และ full (31)"),
                ("README.th.md", "ของทั้ง 35 skills", "ของทั้ง 31 skills"),
                ("docs/usage.md", "The other 26 skills", "The other 27 skills"),
                ("docs/routing.md", "No discipline invokes another skill.", ""),
                ("docs/skills/panda-plan.md", "without loading or dispatching peers", "with its peers"),
            ):
                with self.subTest(name=name, old=old):
                    rejects(name, old, new)
            for name, text in (
                ("docs/routing.md", "Plan automatically loads Brainstorm for new work."),
                ("docs/panda-craft.md", "Direct Plan then dispatches\nthe Impact skill."),
                ("docs/skills/panda-plan.md", "For a defect, Plan calls Debugger first."),
                ("README.md", "Panda Plan invokes peers when needed."),
                ("README.md", "**Plan** loads Brainstorm."),
                ("README.md", "`panda-plan` runs Brainstorm first."),
                ("README.md", "Plan loads Brainstorm without asking."),
                ("README.md", "Plan loads Brainstorm, not Impact."),
                ("README.md", "Plan loads [Panda Brainstorm](x.md) first."),
                ("README.md", "`$panda-plan` invokes `$panda-impact`."),
                ("README.md", "[Panda Plan](x.md) loads Brainstorm."),
                ("README.md", "_Plan_ loads Brainstorm."),
                ("README.md", "Plan in Codex loads Brainstorm."),
                ("README.md", "Plan checks the scope of each request, then loads Brainstorm."),
                ("README.md", "Plan loads Design first."),
                ("README.md", "Plan checks scope, then loads Brainstorm."),
                ("README.md", "Plan never loads Design but dispatches Impact."),
                ("README.th.md", "Panda Plan โหลด Panda Brainstorm"),
                ("README.th.md", "Panda Plan จะโหลด `panda-brainstorm`"),
                ("README.th.md", "Panda Plan โหลด Brainstorm อัตโนมัติ"),
                ("README.th.md", "Plan โหลดทักษะอื่นโดยไม่ต้องถาม"),
                ("README.th.md", "ให้ Panda Plan เรียกใช้ทักษะที่เกี่ยวข้องโดยอัตโนมัติ"),
            ):
                with self.subTest(name=name, text=text):
                    file = root / name
                    saved = file.read_text()
                    file.write_text(saved + "\n\n" + text + "\n")
                    self.assertRegex("\n".join(guidance_errors(root, catalog)), "implicit Plan dispatch")
                    file.write_text(saved + "\n\nPlan never loads a peer skill. "
                                    "Plan starts a review of the diff. Plan starts with research. "
                                    "Plan no longer loads Brainstorm. Plan never loads or dispatches peers. "
                                    "After Plan, Craft runs Review.\n")
                    self.assertEqual(guidance_errors(root, catalog), [])
                    file.write_text(saved)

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
