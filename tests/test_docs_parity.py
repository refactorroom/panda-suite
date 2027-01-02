import re
import unittest

from scripts.catalog import read_json
from scripts.check_manifest_parity import ROOT, docs_errors


# The only commands the v2.4.0 guides may show, in order. The consumer test runs the
# same table against the released v2.3.0 package. Goals are the one translated argument.
GUIDE = read_json(ROOT / "tests/fixtures/releases/upgrade-v2.4.0.json")
TERMS = (
    "v2.3.0", "v2.2.0", "$panda-lead", "$panda-review", "PANDA-ADLC", "PANDA-LOOP", "bin/panda-suite.js",
    ".panda/skills-lock.json", ".panda-suite-*.json", ".panda/config.json", "AGENTS.md", ".codex/hooks.json",
    "PANDA_SUITE_SKIP_UPDATE_CHECK=1", "--no-codex-hook", "--bindings", "--probe-validator", "DRIFT",
    "`pending`", "`ready`", "`unavailable`", "`mismatch`", "alias:", "31", "35", "Codex", "Claude Code",
)
WARNINGS = (
    {"EN": "private backup of", "TH": "ไว้เป็นการส่วนตัว"},
    {"EN": "stop on unexpected changes", "TH": "หากพบสิ่งที่ไม่ได้คาดไว้ให้หยุด"},
    {"EN": "Doctor exits 0 and labels changed skills\n`v2.3.0` and identical ones `unversioned`",
     "TH": "คำสั่ง Doctor จะจบด้วยรหัส 0 ระบุทักษะที่ไฟล์เปลี่ยนเป็น `v2.3.0`\nและทักษะที่ไฟล์เหมือนเดิมเป็น `unversioned`"},
    {"EN": "Exit 1 is expected on core", "TH": "สำหรับ core คำสั่งนี้จะจบด้วยรหัส 1"},
    {"EN": "Expect exit 0 on a healthy full install", "TH": "เมื่อติดตั้ง full ครบและไฟล์ถูกต้อง ควรได้รหัส 0"},
    {"EN": "`mismatch` and exits 1 if the files differ", "TH": "`mismatch` และจบด้วยรหัส 1"},
    {"EN": "`unversioned` and exits 0 without a mismatch", "TH": "จะแจ้ง `unversioned` และจบด้วยรหัส 0"},
    {"EN": "exits 2 with `unavailable`", "TH": "`unavailable` และจบด้วยรหัส 2"},
    {"EN": "A plain v2.4.0 update stops without changes", "TH": "การอัปเดตปกติด้วย v2.4.0 จะหยุดโดยไม่แก้ไฟล์"},
    {"EN": "helper refuses committed changes", "TH": "ไม่รับคอมมิตที่แก้ไฟล์นอกขอบเขตที่มอบหมาย"},
    {"EN": "skills stop before\n  feature, migration, public API, large multi-file or high-risk edits until the\n  required approvals exist",
     "TH": "ทักษะจะหยุดก่อนเพิ่มฟีเจอร์ ย้ายข้อมูลหรือระบบ\n  แก้ API สาธารณะ แก้หลายไฟล์ในวงกว้าง หรือแก้ส่วนที่มีความเสี่ยงสูง จนกว่าจะได้รับอนุมัติที่จำเป็น"},
    {"EN": "Small bounded fixes can still proceed", "TH": "การแก้ไขเล็กที่มีขอบเขตชัดเจนยังทำได้"},
    {"EN": "Neither request authorizes edits or publication", "TH": "ไม่ได้ให้สิทธิ์แก้ไขหรือเผยแพร่ผลงาน"},
    {"EN": "Only the last changed generation is\nrecoverable", "TH": "กู้คืนได้เพียงหนึ่งขั้นก่อนการเปลี่ยนแปลงล่าสุด"},
    {"EN": "rollback stops before changing anything", "TH": "คำสั่งจะหยุดก่อนแก้ไฟล์ใด ๆ"},
    {"EN": "an untagged checkout cannot issue a lock", "TH": "ซอร์สที่ยังไม่ได้ผูกกับแท็กสร้างไฟล์ล็อกไม่ได้"},
    {"EN": "replaces the team lock", "TH": "จะแทนที่ไฟล์ล็อกของทีม"},
    {"EN": "restores the skill files, not the lock", "TH": "คืนเฉพาะไฟล์ทักษะ ไม่ได้คืนไฟล์ล็อก"},
    {"EN": "Assume no v2.4.0 validator archive is available unless\nyou have downloaded a named release asset and verified its digest",
     "TH": "ให้ถือว่ายังไม่มีไฟล์ตัวตรวจสอบของ v2.4.0 จนกว่าคุณจะดาวน์โหลดไฟล์ที่ระบุชื่อไว้ในรีลีส\nและตรวจค่าแฮชแล้ว"},
    {"EN": "never uses a v2.3.0 validator", "TH": "ไม่ใช้ตัวตรวจสอบของ v2.3.0"},
    {"EN": "Do not reuse an earlier result", "TH": "ห้ามใช้ผลตรวจเดิมซ้ำ"},
    {"EN": "CLI rollback cannot restore the\nhost's plugin cache", "TH": "คืนแคชปลั๊กอินของโฮสต์ไม่ได้"},
    {"EN": "so a count proves nothing", "TH": "จำนวนจึงยืนยันรุ่นไม่ได้"},
    {"EN": "used a local copy\nof the 2.4.0 candidate, not GitHub", "TH": "โดยใช้สำเนาในเครื่องของรุ่นทดลอง 2.4.0 ไม่ได้ดึงจาก GitHub"},
    {"EN": "have not been tested", "TH": "ยังไม่ได้ทดสอบ"},
)


def migration_errors(en, th):
    """Compare both languages with the reviewed commands and warnings. Never run Markdown."""
    errors = []
    for lang, section in (("EN", en), ("TH", th)):
        shown = "".join(re.findall(r"^```sh\n(.*?)^```$", section, re.M | re.S)).splitlines()
        expected = [f'node "$CLI" {step["args"]} --destination .agents/skills'.replace(
            "GOAL", '"' + GUIDE["goals"][lang] + '"') for step in GUIDE["steps"]]
        if shown != expected:
            errors.append(f"{lang}: commands differ from the reviewed table")
        errors.extend(f"{lang}: missing {word}" for word in
                      (*TERMS, *(w[lang] for w in WARNINGS)) if word not in section)
    return errors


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

    def test_bilingual_migration(self):
        version = "2.4.0"
        self.assertEqual(read_json(ROOT / "package.json")["version"], version)
        _, en, th = (ROOT / f"docs/v{version}.md").read_text().split("\n## ")
        self.assertEqual(migration_errors(en, th), [])
        for lang, guide, section in (("EN", "README.md", en), ("TH", "README.th.md", th)):
            with self.subTest(language=lang):
                self.assertTrue(section.startswith(f"{lang} · v{version}\n"))
                readme = (ROOT / guide).read_text()
                self.assertIn("](#v240)", readme)
                self.assertIn("](docs/v2.3.0.md)", readme)
                self.assertEqual(readme.split("\n## v2.4.0\n")[1].strip(),
                                 section.split("\n", 1)[1].strip())
                self.assertNotIn("](", section)
                self.assertNotIn("@latest", section)

    def test_migration_drift_in_either_language(self):
        _, en, th = (ROOT / "docs/v2.4.0.md").read_text().split("\n## ")
        sections = {"EN": en, "TH": th}

        def rejects(lang, old, new, count=-1):
            self.assertIn(old, sections[lang])
            changed = dict(sections, **{lang: sections[lang].replace(old, new, count)})
            self.assertTrue(migration_errors(changed["EN"], changed["TH"]), (lang, old))

        for lang in sections:
            for old, new in (
                (" --repin --dry-run --destination", " --repin --destination"),
                ("--profile full --dry-run", "--profile core --dry-run"),
                ("update --destination .agents/skills", "update --destination skills"),
                ("rollback --dry-run --destination .agents/skills\n", "rollback --destination .agents/skills\n"),
                ('node "$CLI" doctor --probe-validator --json --destination .agents/skills\n', ""),
                ('node "$CLI" update', "panda-suite update"),
                ("```sh\n", "```sh\nrm -rf .agents\n"),
            ):
                with self.subTest(language=lang, old=old):
                    rejects(lang, old, new, 1)
            for warnings in WARNINGS:
                with self.subTest(language=lang, warning=warnings[lang]):
                    rejects(lang, warnings[lang], "")
            for term in TERMS:
                rejects(lang, term, "")
