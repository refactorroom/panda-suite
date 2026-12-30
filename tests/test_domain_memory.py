import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from scripts.catalog import ROOT

SCRIPT = ROOT / "skills/panda-plan/scripts/domain_memory.py"
TERM = dict(kind="term", context="Sales", identifier="sales.Order", en="Order",
            th="คำสั่งซื้อ", avoid="request (en)", definition="A purchase awaiting fulfillment.",
            source="sales.py:1", owner="Checkout")
ADR = dict(kind="adr", slug="order-boundary", context="Sales and transport differ.",
           decision="Parse at entry.", rejected="Repeated parsing risks drift.",
           consequences="Maintain one adapter.")


class DomainMemory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.memory = runpy.run_path(str(SCRIPT))["settle"]

    def preview(self, item):
        return self.memory(self.root, item)

    def save(self, item):
        return self.memory(self.root, item, accepted=True, write=self.preview(item)["preimage"])

    def config(self, **fields):
        config = self.root / ".panda/config.json"
        config.parent.mkdir(exist_ok=True)
        config.write_text(json.dumps(dict(profile="core", schema_version=1, **fields)))

    def test_drafts_and_denial(self):
        for item in (TERM, ADR):
            draft = self.preview(item)
            self.assertEqual(draft["status"], "pending")
            self.assertTrue(draft["draft"])
            self.assertEqual(self.memory(self.root, item, accepted=True)["status"], "pending")
            self.assertEqual(self.memory(self.root, item, write=draft["preimage"])["status"], "pending")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_term_context_conflicts_and_reuse(self):
        self.save(TERM)
        path = self.root / "GLOSSARY.md"
        before = path.stat()
        self.assertEqual(self.save(TERM)["status"], "unchanged")
        self.assertEqual(before.st_mtime_ns, path.stat().st_mtime_ns)
        for edit in [dict(definition="Different."), dict(context="sales", identifier="other.Order"),
                     dict(th="อื่น"), dict(identifier=""), dict(definition="Two. Sentences."),
                     dict(avoid=""), dict(en="Order|x")]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                self.save(dict(TERM, **edit))
        self.save(dict(TERM, avoid="request (en), invoice (en)"))
        self.save(dict(TERM, identifier="shipping.Order", context="Shipping",
                       definition="An instruction to dispatch goods.", th="คำสั่งจัดส่ง"))
        text = path.read_text()
        self.assertEqual(text.count("sales.Order"), 1)
        self.assertEqual(text.count("คำสั่งซื้อ"), 1)
        self.assertIn("invoice", text)
        self.assertIn("คำสั่งจัดส่ง", text)

    def test_conventions_config_and_preimages(self):
        (self.root / "docs").mkdir()
        path = self.root / "docs/glossary.md"
        path.write_text("# Terms\n")
        (self.root / "decisions").mkdir()
        self.assertEqual(self.preview(TERM)["path"], "docs/glossary.md")
        self.assertEqual(self.preview(ADR)["path"], "decisions/0001-order-boundary.md")
        self.config(glossary_path="language/terms.md", adr_dir="architecture")
        self.assertEqual(self.save(TERM)["path"], "language/terms.md")
        self.assertEqual(self.save(ADR)["path"], "architecture/0001-order-boundary.md")
        self.assertEqual(path.read_text(), "# Terms\n")
        changed = dict(TERM, owner="Ops")
        key = self.preview(changed)["preimage"]
        dest = self.root / "language/terms.md"
        dest.write_text(dest.read_text() + "\nPreserve this.\n")
        with self.assertRaises(ValueError):
            self.memory(self.root, changed, accepted=True, write=key)
        self.assertTrue(dest.read_text().endswith("Preserve this.\n"))

    def test_escape_and_bad_config(self):
        with tempfile.TemporaryDirectory() as outside:
            (self.root / "link").symlink_to(outside, target_is_directory=True)
            for path in ("../x", "link/test.md", "/etc/example", "", None, "a\\b", ".git/HEAD"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    self.config(glossary_path=path)
                    self.save(TERM)
            self.config(adr_dir="link")
            with self.assertRaises(ValueError):
                self.save(ADR)
            self.assertEqual(list(Path(outside).iterdir()), [])
        (self.root / ".panda/config.json").write_text('{"adr_dir":"a","adr_dir":"b"}')
        with self.assertRaises(ValueError):
            self.save(ADR)

    def test_adr_supersession_and_partial_retry(self):
        path = self.root / "docs/adr/0001-order-boundary.md"
        self.save(TERM)
        with patch("os.link", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.save(ADR)
        self.assertFalse(path.exists())
        self.assertEqual(self.save(TERM)["status"], "unchanged")
        self.save(ADR)
        before = path.read_bytes()
        for section in ("Context", "Decision", "Alternatives Rejected", "Consequences"):
            self.assertIn("## " + section, before.decode())
        self.assertEqual(self.save(ADR)["status"], "unchanged")
        self.assertEqual(self.save(dict(ADR, slug="same-choice"))["path"],
                         "docs/adr/0001-order-boundary.md")
        with self.assertRaises(ValueError):
            self.save(dict(ADR, decision="Different."))
        successor = dict(ADR, slug="next", decision="Change the parser.", supersedes="0001")
        self.save(successor)
        self.assertIn("(0001-order-boundary.md)", (path.parent / "0002-next.md").read_text())
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.save(successor)["status"], "unchanged")

    def test_accepted_chain_replay_by_slug_and_body_is_read_only(self):
        self.config(adr_dir="architecture")
        first = self.save(ADR)
        self.assertEqual(first["applicability"], "current")
        second = dict(ADR, slug="next", decision="Move the parser.", supersedes="0001")
        third = dict(ADR, slug="last", decision="Use a shared parser.", supersedes="0002")
        replacement = self.save(second)
        folder = self.root / "architecture"

        def files():
            return {p.name: p.read_bytes() for p in folder.iterdir()}

        before = files()
        for item in (ADR, dict(ADR, slug="alias")):
            row = self.save(item)
            self.assertEqual(row["status"], "unchanged")
            self.assertEqual(row["path"], first["path"])
            self.assertEqual(row["applicability"], "superseded")
            self.assertEqual(row["successor_path"], replacement["path"])
        self.assertEqual(files(), before)
        final = self.save(third)
        original = self.preview(ADR)
        self.save(dict(ADR, slug="other", decision="Unrelated."))
        before = files()
        self.assertEqual(self.preview(ADR), original)
        for item in (ADR, second):
            self.assertEqual(self.save(item)["successor_path"], final["path"])
        row = self.save(third)
        self.assertEqual(row["status"], "unchanged")
        self.assertEqual(row["applicability"], "current")
        self.assertNotIn("successor_path", row)
        self.assertEqual(files(), before)

    def test_unrelated_high_number_cannot_prevent_replay(self):
        original = self.save(ADR)
        final = self.root / "docs/adr/9999-unrelated.md"
        final.write_text("# Unrelated\n\nStatus: Accepted\n")
        self.assertEqual(self.preview(dict(ADR, slug="alias"))["path"], original["path"])
        with self.assertRaisesRegex(ValueError, "exhausted"):
            self.preview(dict(ADR, slug="new", decision="New."))

    def test_only_structural_accepted_links_retire_a_decision(self):
        path = self.root / self.save(ADR)["path"]
        link = f"Supersedes [0001]({path.name})"
        self.save(dict(ADR, slug="narrative", decision=link))
        proposed = self.preview(dict(ADR, slug="draft", decision="New.", supersedes="0001"))
        self.assertNotIn("applicability", proposed)
        (self.root / proposed["path"]).write_text(proposed["draft"])
        (path.parent / "0004-quote.md").write_text(f"# Quote\n\nStatus: Accepted\n\n> {link}\n")
        (path.parent / "0005-code.md").write_text(f"# Code\n\nStatus: Accepted\n\n~~~\n{link}\n~~~\n")
        self.assertEqual(self.preview(ADR)["applicability"], "current")
        with self.assertRaisesRegex(ValueError, "reconcile"):
            self.preview(dict(ADR, slug="bad", decision="Invalid.", supersedes="0003"))

    def test_ambiguous_history_blocks_publication(self):
        first = self.root / self.save(ADR)["path"]
        second = self.root / self.save(dict(ADR, slug="next", decision="Second.",
                                            supersedes="0001"))["path"]
        line = f"Supersedes [0001]({first.name})"
        for name, content in [
            ("0003-dangling.md", "Supersedes [9999](9999-gone.md)"),
            ("0003-wrong.md", f"Supersedes [0002]({first.name})"),
            ("0003-forged.md", "Supersedes [0001](0001-other.md)"),
            ("0003-fork.md", line),
            ("0003-unparseable.md", "Supersedes [0001](missing"),
            ("0002-duplicate.md", ""),
            ("0001-order-boundary.md", f"Supersedes [0002]({second.name})"),
        ]:
            with self.subTest(name=name):
                path = first.parent / name
                original = path.read_bytes() if path.exists() else None
                path.write_text(f"# {path.stem}\n\nStatus: Accepted\n\n{content}\n")
                before = {p: p.read_bytes() for p in first.parent.iterdir()}
                with self.assertRaisesRegex(ValueError, "reconcile"):
                    self.preview(ADR)
                with self.assertRaisesRegex(ValueError, "reconcile"):
                    self.memory(self.root, dict(ADR, slug="new"), accepted=True, write="stale")
                self.assertEqual({p: p.read_bytes() for p in first.parent.iterdir()}, before)
                if original is None:
                    path.unlink()
                else:
                    path.write_bytes(original)

    def test_recheck_chain_before_publishing_or_replaying(self):
        first = self.root / self.save(ADR)["path"]
        replacement = dict(ADR, slug="later", decision="Change.", supersedes="0001")
        approval = self.preview(replacement)["preimage"]
        before = first.read_bytes()
        first.write_bytes(before.replace(b"Parse at entry.", b"Changed by user."))
        with self.assertRaisesRegex(ValueError, "stale preview"):
            self.memory(self.root, replacement, accepted=True, write=approval)
        self.assertIn(b"Changed by user.", first.read_bytes())
        self.assertEqual(list(first.parent.iterdir()), [first])
        first.write_bytes(before)
        current = self.preview(ADR)["preimage"]
        next_adr = dict(replacement, slug="different", decision="Different.")
        self.save(next_adr)
        with self.assertRaisesRegex(ValueError, "reconcile"):
            self.memory(self.root, replacement, accepted=True, write=approval)
        with self.assertRaisesRegex(ValueError, "reconcile"):
            self.preview(replacement)
        with self.assertRaisesRegex(ValueError, "stale preview"):
            self.memory(self.root, ADR, accepted=True, write=current)
        self.assertEqual(first.read_bytes(), before)
        self.assertEqual(len(list(first.parent.iterdir())), 2)

    def test_both_standalone_helpers_identify_the_successor(self):
        self.save(ADR)
        second = self.save(dict(ADR, slug="next", decision="New.", supersedes="0001"))
        for name in ("panda-plan", "panda-examine"):
            tool = ROOT / "skills" / name / "scripts/domain_memory.py"
            output = subprocess.check_output([sys.executable, "-I", str(tool), str(self.root)],
                                             input=json.dumps(ADR), text=True)
            self.assertEqual(json.loads(output)["successor_path"], second["path"])

    def test_partial_markdown_row_cannot_bypass_conflict(self):
        self.save(TERM)
        path = self.root / "GLOSSARY.md"
        text = path.read_text().replace("| sales.Order", "sales.Order")
        path.write_text(text)
        with self.assertRaises(ValueError):
            self.save(dict(TERM, definition="A different meaning."))
        self.assertEqual(path.read_text(), text)

    def test_adr_preserves_crlf_under_alias(self):
        path = self.root / self.save(ADR)["path"]
        raw = path.read_bytes().replace(b"\n", b"\r\n")
        path.write_bytes(raw)
        for slug in ("alias", ADR["slug"]):
            self.assertEqual(self.save(dict(ADR, slug=slug))["status"], "unchanged")
            self.assertEqual(path.read_bytes(), raw)

    def test_number_collision(self):
        items = [ADR, dict(ADR, slug="other", decision="Separate decision.")]
        keys = [self.preview(row)["preimage"] for row in items]

        def attempt(i):
            try:
                return self.memory(self.root, items[i], accepted=True, write=keys[i])["status"]
            except ValueError:
                return "stale"

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, range(2)))
        self.assertCountEqual(results, ["written", "stale"])
        self.save(items[results.index("stale")])
        folder = self.root / "docs/adr"
        self.assertEqual(sorted(p.name[:4] for p in folder.iterdir()), ["0001", "0002"])
        (folder / "0002-duplicate.md").touch()
        with self.assertRaises(ValueError):
            self.save(dict(ADR, slug="third"))

    def test_identical_standalone_resources(self):
        for role in ("panda-examine", "panda-plan"):
            folder = ROOT / "skills" / role
            for name in ("glossary.md", "adr.md"):
                self.assertEqual((folder / "references" / name).read_bytes(),
                                 (ROOT / "contracts" / name).read_bytes())
            tool = folder / "scripts/domain_memory.py"
            self.assertEqual(tool.read_bytes(), SCRIPT.read_bytes())
            output = subprocess.check_output([sys.executable, "-I", str(tool), str(self.root)],
                                             input=json.dumps(TERM), text=True)
            self.assertEqual(json.loads(output)["status"], "pending")
        self.assertFalse(list(self.root.iterdir()))
