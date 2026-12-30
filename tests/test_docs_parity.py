import re
import unittest

from scripts.catalog import read_json
from scripts.check_manifest_parity import ROOT, docs_errors


class Documentation(unittest.TestCase):
    def test_bilingual_flags(self):
        for path in ["README.md", "README.th.md"]:
            text = (ROOT / path).read_text()
            self.assertFalse(docs_errors(path, text))
            for flag in (
                "profiles list",
                "explain panda-plan",
                "doctor --json",
                "validate plan",
                "--root",
                "--yes",
                "--stub",
                "--non-interactive",
                "--profile",
                "--dry-run",
                "rollback",
                "invocation_mode",
            ):
                self.assertTrue(docs_errors(path, text.replace(flag, "missing")))

    def test_historical_migration(self):
        _, en, th = (ROOT / "docs/v2.3.0.md").read_text().split("\n## ")
        for lang, section, goal in (("EN", en, "review the diff"), ("TH", th, "ช่วยตรวจโค้ด")):
            self.assertTrue(section.startswith(f"{lang} · v2.3.0\n"))
            self.assertNotIn("](", section)
            self.assertNotIn("@latest", section)
            for term in ("v2.2.0", "$panda-lead", "$panda-review", "core", "full",
                         "Design", "Examine", "Verify Bootstrap", "Correct",
                         "Codex", "Claude", "--repin", "update --profile full --dry-run",
                         "doctor --adlc", f'suggest "{goal}"', ".panda/skills-lock.json",
                         "rollback --dry-run"):
                self.assertIn(term, section)

    def check_guide(self, lang, section, readme, goal, warning):
        self.assertTrue(section.startswith(f"{lang} · v2.4.0\n"))
        self.assertEqual(readme.count("](#v240)"), 1)
        self.assertEqual(readme.count("\n## v2.4.0\n"), 1)
        self.assertEqual(readme.split("\n## v2.4.0\n")[1].strip(),
                         section.split("\n", 1)[1].strip())
        self.assertNotIn("](", section)
        self.assertNotIn("@latest", section)
        for term in (
            warning, "v2.3.0", "v2.2.0", "`core`", "`full`", "35", "31",
            "OLD_CLI=/opt/panda/2.3.0/package/bin/panda-suite.js",
            "CLI=/opt/panda/2.4.0/package/bin/panda-suite.js",
            "export PANDA_SUITE_SKIP_UPDATE_CHECK=1", ".panda-suite-state.json",
            "previous.path", ".panda/config.json", ".panda/skills-lock.json", "AGENTS.md",
            "CLAUDE.md", "init --dry-run", ".codex/hooks.json", ".codex/panda-quoted.cjs",
            "--no-codex-hook", "$panda-lead", "$panda-review", "Codex", "Claude Code",
            "data.generations", "unversioned", "refresh", "drift", "status=ok",
            "data.contract=current", "data.checks.lock.status=mismatch",
            'node "$CLI" update --repin --dry-run --destination .agents/skills',
            'node "$CLI" update --repin --destination .agents/skills',
            'node "$CLI" doctor --probe-validator --json --destination .agents/skills',
            "download_verified=false", "available: true", "data.validator.operational=ready",
            "untested", "failed", "unavailable", "readerDigest", "historical_review=independent",
            "review=pending", "--bindings FILE", "validate checkpoint", "schema_version",
            "plan_hash", "aliases", "BINDINGS_REQUIRED", "applicability=superseded",
            "successor_path", "packageManager",
        ):
            self.assertIn(term, section)

        steps = [
            "doctor --json", "doctor --json", "update --dry-run", "update",
            "doctor --json", f'suggest "{goal}" --json', "doctor --adlc --json",
            "update --profile full --dry-run", "update --profile full", "doctor --adlc --json",
            "rollback --dry-run", "rollback", "doctor --json",
        ]
        blocks = re.findall(r"^```sh\n(.*?)^```$", section, re.M | re.S)
        self.assertEqual(len(blocks), 4)
        self.assertEqual(
            "".join(blocks).splitlines(),
            [f'node "$CLI" {step} --destination .agents/skills' if i else
             f'node "$OLD_CLI" {step} --destination .agents/skills' for i, step in enumerate(steps)],
        )

    def test_bilingual_migration(self):
        self.assertEqual(read_json(ROOT / "package.json")["version"], "2.4.0")
        _, en, th = (ROOT / "docs/v2.4.0.md").read_text().split("\n## ")
        for lang, path, section, goal, warning in (
            ("EN", "README.md", en, "review the diff", "Stop on unexpected changes."),
            ("TH", "README.th.md", th, "ช่วยตรวจโค้ด", "หยุดเมื่อพบการเปลี่ยนแปลงที่ไม่คาดไว้"),
        ):
            with self.subTest(language=lang):
                readme = (ROOT / path).read_text()
                self.check_guide(lang, section, readme, goal, warning)
                # Changing both copies must still fail even though they match each other.
                for before, after in (
                    ("--dry-run", "--yes"), (warning, ""), ("--profile full", "--profile core"),
                    ("2.3.0/package", "2.2.0/package"), ("download_verified=false", "download_verified=true"),
                ):
                    with self.subTest(mutation=before), self.assertRaises(AssertionError):
                        self.check_guide(lang, section.replace(before, after),
                                         readme.replace(before, after), goal, warning)

    def test_site_upgrades_link_to_current_release_and_keep_previous_guide(self):
        home = (ROOT / "site/index.md").read_text()
        self.assertIn('href="release-v2-4-0.html">Upgrading from v2.3.0?', home)
        self.assertIn('href="release-v2-4-0.html">Release notes', home)
        pages = (ROOT / "scripts/build-docs.py").read_text()
        for release in ("2.3.0", "2.4.0"):
            self.assertIn(f"'docs/v{release}.md'", pages)
