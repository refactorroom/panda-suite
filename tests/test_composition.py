import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.catalog import ROOT, read_json, resolve_catalog
from scripts.package_inventory import write_inventory


class Composition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        for name in ("skills", "contracts", "bin"):
            shutil.copytree(ROOT / name, cls.root / name)
        shutil.copy(ROOT / "profiles.json", cls.root)

    def reject(self, path, transform, code):
        file = self.root / path
        original = file.read_text()
        try:
            changed = transform(original)
            self.assertNotEqual(changed, original)
            file.write_text(changed)
            with self.assertRaisesRegex(ValueError, code):
                write_inventory(self.root)
        finally:
            file.write_text(original)

    def test_headers(self):
        for replacement in ("[", '"true"', "true\ntier: orchestrator", "yes", "false"):
            with self.subTest(replacement=replacement):
                self.reject("skills/panda-lead/SKILL.md",
                            lambda s: s.replace("invocation: true", "invocation: " + replacement),
                            "HEADER")
        self.reject("contracts/overlays.json", lambda s: s.replace('"sha256": "', '"sha256": "0'),
                    "OVERLAY")
        self.reject("profiles.json", lambda s: s.replace('"extends": []', '"extends": ["core"]', 1),
                    "PROFILE")
        self.reject("skills/panda-lead/agents/openai.yaml",
                    lambda s: s.replace("false", "true"), "POLICY")

    def test_hidden_calls(self):
        for source in ("SKILL.md", "references/planning.md"):
            for instruction in ("Invoke panda-review", "Load $panda-lead", "Call ${skill}",
                                "Use Lead to coordinate the remaining units.", "Always invoke Lead.",
                                "Run /panda-suite:panda-lead now.", "Then invoke lead.",
                                "Use Panda Impact", "Call /panda-lead", "Use Brainstorm",
                                "Invoke Review", "Automatically load and apply `panda-impact`",
                                "Dispatch to panda-unknown", "Invoke panda-suite:panda-test"):
                with self.subTest(source=source, instruction=instruction):
                    self.reject("skills/panda-plan/" + source, lambda s: s + "\n" + instruction,
                                "COMPOSITION")
        self.reject("skills/panda-lead/SKILL.md", lambda s: s + "\nInvoke panda-plan",
                    "COMPOSITION")

    def test_edges(self):
        def change(edit):
            def mutate(s):
                doc = json.loads(s)
                edit(doc["edges"])
                return json.dumps(doc)
            self.reject("contracts/composition.json", mutate, "COMPOSITION")

        change(lambda rows: rows.append(rows[0]))
        change(lambda rows: rows[0].update(source="../SKILL.md"))
        change(lambda rows: rows[0].update(trigger=" "))
        change(lambda rows: rows[0].update(to="panda-craft", kind="invoke"))
        change(lambda rows: rows[0].update({"from": "panda-plan", "kind": "invoke"}))
        change(lambda rows: rows.pop(0))

    def test_release_generations_are_closed_and_complete(self):
        legacy = read_json(ROOT / "contracts/composition.json")["legacy"]
        for version in ("2.2.0", "2.3.0"):
            released = read_json(ROOT / f"tests/fixtures/releases/v{version}.json")
            self.assertEqual(legacy["v" + version].keys(), released["modes"].keys())
        self.reject("contracts/composition.json", lambda s: s.replace('"v2.3.0"', '"v2.4.0"'),
                    "legacy generations")
        value = legacy["v2.3.0"]["panda-plan"]
        self.reject("contracts/composition.json", lambda s: s.replace(value, value[:-1]), "v2.3.0")

    def test_cycles_and_handoff(self):
        def cycle(text):
            doc = json.loads(text)
            doc["edges"].append({"from": "panda-craft", "to": "panda-lead",
                                 "kind": "handoff", "source": "SKILL.md",
                                 "trigger": "explicit selection"})
            return json.dumps(doc)

        self.reject("contracts/composition.json", cycle, "COMPOSITION: cyclic")
        self.reject("contracts/resources.json", lambda text: text.replace(
            '"references/planning.md":', '"SKILL.md": "recursive", "references/planning.md":', 1),
            "COMPOSITION: read cycle")

    def test_direct_and_named(self):
        cat = resolve_catalog()
        self.assertEqual(len(cat), 35)
        edges = read_json(ROOT / "contracts/composition.json")["edges"]
        for owner in ("panda-lead", "panda-craft"):
            self.assertEqual({e["to"] for e in edges if e["from"] == owner and e["kind"] == "invoke"},
                             {n for n, row in cat.items() if row["tier"] == "discipline"})
        self.assertTrue(any(e["from"] == "panda-lead" and e["to"] == "panda-craft"
                            and e["kind"] == "handoff" for e in edges))
        for skill, phrase in (("plan", "local checks"), ("execute", "one authorized unit"),
                              ("refactor", "chosen invariant"), ("craft", "explicit selection")):
            self.assertIn(phrase, (self.root / f"skills/panda-{skill}/SKILL.md").read_text().lower())
        path = self.root / "skills/panda-plan/SKILL.md"
        original = path.read_text()
        try:
            path.write_text(original + "\nRecommend panda-review for a separate review.\n")
            write_inventory(self.root)
        finally:
            path.write_text(original)
