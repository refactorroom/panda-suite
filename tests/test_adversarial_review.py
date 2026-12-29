"""Observe off-hunk behavior and check the actual index of a disposable repo."""

import os
from pathlib import Path
import runpy
from unittest.mock import patch


MODEL = runpy.run_path(str(Path(__file__).parent / "fixtures/review-feedback/rehearsal.py"))
GIT, REVIEW = MODEL["GIT"], MODEL["REVIEW"]


class Consumer(MODEL["Checkout"]):
    def test_unchanged_consumer_fails_while_peer_stays_green(self):
        before = self.observe()
        self.assertEqual(before, (0, "91"))
        self.cart.write_bytes(MODEL["BROKEN"])
        frozen = self.state()
        after = self.observe()
        self.assertEqual(after, (1, "ValueError: unknown unit"))
        self.assertEqual(self.observe("preview"), before)
        self.assertNotIn(b"consumer.py", self.patch())
        self.assertIn(b'+    return f"cent:', self.patch())
        line, = [n for n, text in enumerate(self.cart.read_text().splitlines(), 1) if '"cent:' in text]
        trace = dict(diff=self.digest(), classification="defect", trigger="export 101",
                     changed=f"cart.py:{line}", caller="consumer.export", peer="consumer.preview",
                     consumer="cart.parse_receipt", expected=str(before), actual=str(after),
                     evidence="python consumer.py export 101", impact="receipt export fails",
                     kind="run", verified=True)
        for kind in ("run", "failing test", "execution trace"):
            self.assertTrue(REVIEW["supported"](self.digest(), trace | dict(kind=kind)))
        for field in trace:
            with self.subTest(missing=field):
                self.assertFalse(REVIEW["supported"](self.digest(),
                                                      {k: v for k, v in trace.items() if k != field}))
        for change in (dict(verified=1), dict(kind="speculation"), dict(diff="0" * 64),
                       dict(classification="coverage"), dict(actual=str(before))):
            self.assertFalse(REVIEW["supported"](self.digest(), trace | change))
        self.assertEqual(self.state(), frozen)
        self.cart.write_bytes(MODEL["CART"].replace(b"def receipt", b"# Display amount\ndef receipt"))
        self.assertEqual(self.observe(), before)
        self.assertFalse(REVIEW["supported"](self.digest(), trace | dict(
            diff=self.digest(), classification="style", actual="comment added")))


class Index(MODEL["Checkout"]):
    def check(self, patch, tree):
        GIT["verify_index"](self.root, base=self.base, reviewed=patch, tree=tree)

    def test_nested_rehearsal_preserves_outer_index_and_head(self):
        self.cart.write_bytes(MODEL["BROKEN"])
        self.git("add", "--", "cart.py")
        frozen = self.state()
        outer = str(self.root / ".git/index")
        with patch.dict(os.environ, GIT_INDEX_FILE=outer):
            inner = MODEL["Checkout"]()
            try:
                inner.setUp()
                self.assertEqual(self.state(), frozen)
                inner.cart.write_bytes(MODEL["REPAIRED"])
                reviewed = inner.patch()
                inner.git("add", "--", "cart.py")
                tree = inner.git("write-tree").decode().strip()
                GIT["verify_index"](inner.root, base=inner.base, reviewed=reviewed, tree=tree)
                self.assertEqual(self.state(), frozen)
            finally:
                inner.doCleanups()
            self.assertEqual(os.environ["GIT_INDEX_FILE"], outer)
        self.assertEqual(self.state(), frozen)

    def test_subdirectory_review_cannot_hide_a_staged_sibling(self):
        child = self.root / "child"
        child.mkdir()
        (child / "note").write_text("approved")
        self.git("config", "diff.relative", "true")
        self.git("add", "--", "child/note")
        tree = self.git("write-tree").decode().strip()
        reviewed = self.git("-C", "child", "diff", "--cached", *GIT["PATCH"], self.base, "--")
        GIT["verify_index"](child, base=self.base, reviewed=reviewed, tree=tree)
        self.cart.write_bytes(MODEL["BROKEN"])
        self.git("add", "--", "cart.py")
        with self.assertRaisesRegex(ValueError, "patch"):
            GIT["verify_index"](child, base=self.base, reviewed=reviewed, tree=tree)
        with self.assertRaisesRegex(ValueError, "tree"):
            GIT["verify_index"](child, base=self.base, reviewed=self.patch(), tree=tree)

    def test_partial_stage_preserves_unrelated_work_and_identifies_drift(self):
        self.cart.write_bytes(MODEL["REPAIRED"])
        reviewed = self.patch()
        self.git("add", "--", "cart.py")
        tree = self.git("write-tree").decode().strip()
        self.cart.write_bytes(self.cart.read_bytes() + b"\n# unrelated work\n")
        frozen = self.state()
        self.check(reviewed, tree)
        self.assertEqual(self.state(), frozen)
        self.git("add", "--", "cart.py")
        changed = self.state()
        with self.assertRaisesRegex(ValueError, "patch"):
            self.check(reviewed, tree)
        with self.assertRaisesRegex(ValueError, "tree"):
            self.check(self.patch(), tree)
        self.assertEqual(self.state(), changed)

    def test_unstaged_fix_cannot_clear_a_bad_index(self):
        self.cart.write_bytes(MODEL["BROKEN"])
        self.git("add", "--", "cart.py")
        tree = self.git("write-tree").decode().strip()
        staged = self.git("show", ":cart.py")
        self.assertEqual(self.cart.read_bytes(), staged)
        self.assertEqual(self.observe(), (1, "ValueError: unknown unit"))
        self.cart.write_bytes(MODEL["REPAIRED"])
        self.assertEqual(self.observe(), (0, "91"))
        frozen = self.state()
        with self.assertRaisesRegex(ValueError, "patch"):
            self.check(self.patch(), tree)
        self.assertEqual(self.state(), frozen)

    def test_exact_patch_before_and_after_commit(self):
        self.cart.write_bytes(MODEL["REPAIRED"])
        patch = self.patch()
        self.git("add", "--", "cart.py")
        tree = self.git("write-tree").decode().strip()
        self.git("diff", "--cached", "--check")
        self.check(patch, tree)
        self.git("commit", "-qm", "fix(receipt): retain cents for export")
        self.assertEqual(self.git("rev-parse", "HEAD^{tree}").decode().strip(), tree)
        self.assertEqual(self.git("diff", *GIT["PATCH"], self.base, "HEAD", "--"), patch)
        self.git("commit", "--allow-empty", "-qm", "next parent")
        with self.assertRaisesRegex(ValueError, "parent"):
            self.check(patch, tree)
