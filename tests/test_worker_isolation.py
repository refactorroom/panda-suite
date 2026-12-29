"""Exercise the standalone Lead guard in real disposable Git worktrees."""

import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "tests/fixtures/worker-isolation/check.py"


class WorkerIsolation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.repo = self.home / "owner"
        self.repo.mkdir()
        self.env = dict(PATH=os.environ["PATH"], HOME=str(self.home), GIT_CONFIG_NOSYSTEM="1",
                        LC_ALL="C", GIT_TERMINAL_PROMPT="0")
        self.git(self.repo, "init", "-q", "-b", "main")
        self.git(self.repo, "config", "user.name", "Fixture")
        self.git(self.repo, "config", "user.email", "fixture@example.invalid")
        for name in ("price", "quantity"):
            (self.repo / name).write_text("1")
        self.git(self.repo, "add", "price", "quantity")
        self.git(self.repo, "commit", "-qm", "baseline")
        self.base = self.git(self.repo, "rev-parse", "HEAD")
        install = runpy.run_path(str(ROOT / "scripts/install-skills.py"))["install"]
        dest = self.home / "installed"
        install(ROOT, dest, ["panda-lead"])
        self.module = runpy.run_path(str(dest / "panda-lead/scripts/isolation.py"))
        self.batch = self.module["Batch"](self.repo, self.base)

    def git(self, root, *args):
        return subprocess.check_output(["git", *args], cwd=root, env=self.env, text=True).strip()

    def start(self, unit, worker, *, review=False):
        tree = self.home / worker
        branch = "workers/" + worker
        attempt = self.batch.reserve(unit, worker, tree, branch, review=review, authorized=True)
        self.git(self.repo, "worktree", "add", "-qb", branch, str(tree), self.base)
        self.batch.start(attempt, authorized=True)
        return attempt

    def check(self, tree, expected):
        result = subprocess.run([sys.executable, "-I", str(CHECK)], cwd=tree,
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stderr)
        if expected:
            self.assertIn("outside approved range", result.stderr)
        return result.stdout.strip()

    def deliver(self, attempt, value):
        (attempt.tree / attempt.unit).write_text(str(value))
        self.check(attempt.tree, 0)
        self.git(attempt.tree, "commit", "-qam", attempt.unit)
        return self.batch.finish(attempt, "passed")

    def test_disjoint_branches_fail_together_then_retry_from_pin(self):
        a = self.start("price", "one")
        b = self.start("quantity", "two")
        self.assertNotEqual(a.tree, b.tree)
        self.assertEqual((a.base, b.base), (self.base, self.base))
        one = self.deliver(a, 4)
        two = self.deliver(b, 3)
        self.assertEqual(self.check(self.repo, 0), "1")
        bad = self.home / "bad"
        self.git(self.repo, "worktree", "add", "-qb", "bad", str(bad), self.base)
        self.assertEqual(self.batch.check_join([a, b]), [one, two])
        self.git(bad, "merge", "-q", "--no-edit", one)
        self.git(bad, "merge", "-q", "--no-edit", two)
        self.check(bad, 1)
        self.assertEqual(self.git(self.repo, "rev-parse", "HEAD"), self.base)
        with self.assertRaises(ValueError):
            self.start("quantity", "two")
        retry = self.start("quantity", "three")
        self.assertEqual(retry.attempt, 2)
        self.assertEqual((retry.tree / "quantity").read_text(), "1")
        self.assertEqual((b.tree / "quantity").read_text(), "3")
        three = self.deliver(retry, 2)
        good = self.home / "candidate"
        self.git(self.repo, "worktree", "add", "-qb", "candidate", str(good), self.base)
        self.assertEqual(self.batch.check_join([a, retry]), [one, three])
        for tip in (one, three):
            self.git(good, "merge", "-q", "--no-edit", tip)
        self.assertEqual(self.check(good, 0), "8")
        proof = self.git(good, "rev-parse", "HEAD")
        self.git(self.repo, "merge", "-q", "--ff-only", proof)
        self.assertEqual(self.check(self.repo, 0), "8")
        with self.assertRaises(ValueError):
            self.batch.check_join([a, retry])
        for item in (a, retry):
            self.batch.check_cleanup(item, proof, authorized=True, stopped=True)
            self.git(self.repo, "worktree", "remove", str(item.tree))
            self.assertFalse(item.tree.exists())
        with self.assertRaises(ValueError):
            self.batch.check_cleanup(b, proof, authorized=True, stopped=True)
        self.assertTrue(b.tree.exists())

    def test_refusal_collisions_and_fresh_reviews(self):
        before = self.git(self.repo, "worktree", "list", "--porcelain")
        with self.assertRaises(ValueError):
            self.batch.reserve("price", "one", self.home / "one", "workers/one", authorized=False)
        self.assertEqual(before, self.git(self.repo, "worktree", "list", "--porcelain"))
        a = self.start("price", "one")
        for path, branch in [(a.tree, "other"), (self.repo, "other"),
                             (self.home / "other", a.branch), (self.home / "other", "main"),
                             (self.home / "other", "main/sub")]:
            with self.subTest(path=path, branch=branch), self.assertRaises(ValueError):
                self.batch.reserve("quantity", "other", path, branch, authorized=True)
        with self.assertRaises(ValueError):
            self.batch.reserve("price", "duplicate", self.home / "other", "dup", authorized=True)
        with self.assertRaises(ValueError):
            self.batch.check_cleanup(a, self.base, authorized=True, stopped=True)
        self.batch.finish(a, "failed")
        fresh = self.module["Batch"](self.repo, self.base, prior_workers=self.batch.records)
        with self.assertRaises(ValueError):
            fresh.reserve("review", "one", self.home / "new", "new", review=True, authorized=True)
        with self.assertRaises(ValueError):
            self.batch.reserve("review", "one", self.home / "new", "new", review=True, authorized=True)
        r = self.start("review", "peer", review=True)
        (r.tree / "price").write_text("2")
        with self.assertRaises(ValueError):
            self.batch.pause(r, reason="costly review", necessary=True)
        self.batch.finish(r, "cancelled")
        self.assertTrue(r.tree.exists())
        with self.assertRaises(ValueError):
            self.batch.reserve("another", "peer", self.home / "last", "last", review=True, authorized=True)
        self.git(self.repo, "commit", "--allow-empty", "-qm", "base moved")
        with self.assertRaises(ValueError):
            self.batch.reserve("next", "new", self.home / "new", "new", authorized=True)

    def test_resume_requires_current_expensive_state(self):
        a = self.start("price", "one")
        with self.assertRaises(ValueError):
            self.batch.pause(a, reason="costly operation", necessary=True)
        (a.tree / "price").write_text("2")
        for reason, necessary in [("", True), ("routine", False)]:
            with self.assertRaises(ValueError):
                self.batch.pause(a, reason=reason, necessary=necessary)
        self.batch.pause(a, reason="retain expensive migration", necessary=True)
        with self.assertRaises(ValueError):
            self.batch.resume(a, authorized=False)
        (a.tree / "price").write_text("3")
        with self.assertRaises(ValueError):
            self.batch.resume(a, authorized=True)
        (a.tree / "price").write_text("2")
        self.batch.resume(a, authorized=True)
        self.batch.finish(a, "cancelled")
        with self.assertRaises(ValueError):
            self.batch.resume(a, authorized=True)
        self.assertEqual((a.tree / "price").read_text(), "2")

    def test_live_handle_and_expired_process(self):
        a = self.start("price", "one")
        with subprocess.Popen([sys.executable, "-I", "-c", "input()"], cwd=a.tree,
                              env=self.env, stdin=subprocess.PIPE) as child:
            try:
                with self.assertRaises(ValueError):
                    self.batch.track(a, child.pid)
                self.batch.track(a, child)
                with self.assertRaises(ValueError):
                    self.batch.finish(a, "passed")
                self.batch.pause(a, reason="long build", necessary=True)
                self.batch.resume(a, authorized=True)
                self.batch.pause(a, reason="long build", necessary=True)
            finally:
                child.communicate(b"done\n", timeout=10)
        with self.assertRaises(ValueError):
            self.batch.resume(a, authorized=True)
        self.assertTrue(a.tree.exists())

    def test_cleanup_rechecks_ownership_head_and_local_files(self):
        a = self.start("price", "one")
        tip = self.deliver(a, 2)
        self.git(self.repo, "merge", "-q", "--ff-only", tip)
        for auth, stopped, proof in [(False, True, tip), (True, False, tip),
                                     (True, None, tip), (True, True, self.base)]:
            with self.assertRaises(ValueError):
                self.batch.check_cleanup(a, proof, authorized=auth, stopped=stopped)
        for name in ("price", "untracked", "ignored"):
            file = a.tree / name
            if name == "ignored":
                (self.repo / ".git/info/exclude").write_text("ignored\n")
            file.write_text("preserve")
            with self.assertRaises(ValueError):
                self.batch.check_cleanup(a, tip, authorized=True, stopped=True)
            self.assertEqual(file.read_text(), "preserve")
            if name == "price":
                file.write_text("2")
            else:
                file.unlink()
        self.git(a.tree, "update-index", "--assume-unchanged", "price")
        (a.tree / "price").write_text("hidden")
        with self.assertRaises(ValueError):
            self.batch.check_cleanup(a, tip, authorized=True, stopped=True)
        self.git(a.tree, "update-index", "--no-assume-unchanged", "price")
        (a.tree / "price").write_text("2")
        self.git(a.tree, "switch", "-qc", "another")
        with self.assertRaises(ValueError):
            self.batch.check_cleanup(a, tip, authorized=True, stopped=True)
        self.assertTrue(a.tree.exists())

    def test_recheck_after_reservation(self):
        path = self.home / "reserved"
        job = self.batch.reserve("price", "one", path, "held", authorized=True)
        with self.assertRaises(ValueError):
            self.batch.reserve("other", "two", path, "other", authorized=True)
        self.git(self.repo, "worktree", "add", "-qb", "held", str(path), self.base)
        with self.assertRaises(ValueError):
            self.batch.start(job, authorized=False)
        self.git(self.repo, "commit", "--allow-empty", "-qm", "moved")
        with self.assertRaises(ValueError):
            self.batch.start(job, authorized=True)
        self.assertTrue(path.exists())
        self.batch.finish(job, "cancelled")

    def test_cancellation_preserves_live_tree_and_blocks_overlapping_retry(self):
        a = self.start("price", "one")
        with subprocess.Popen([sys.executable, "-I", "-c", "input()"], cwd=a.tree,
                              env=self.env, stdin=subprocess.PIPE) as child:
            try:
                self.batch.track(a, child)
                self.batch.finish(a, "cancelled")
                with self.assertRaises(ValueError):
                    self.batch.check_cleanup(a, self.base, authorized=True, stopped=True)
                with self.assertRaises(ValueError):
                    self.start("price", "two")
                self.assertIsNone(child.poll())
            finally:
                child.communicate(b"done\n", timeout=10)
        retry = self.start("price", "two")
        self.assertEqual(retry.attempt, 2)
        self.assertTrue(a.tree.exists())
        self.assertNotEqual(a.worker, retry.worker)

    def test_serial_fallback_without_dispatch(self):
        rules = (self.home / "installed/panda-lead/references/handoff.md").read_text()
        self.assertIn("safe native serial work", rules)
        self.assertIn("Block unavailable independent review", rules)
        before = self.git(self.repo, "worktree", "list", "--porcelain")
        for name, value, total in [("price", "4", "4"), ("quantity", "2", "8")]:
            (self.repo / name).write_text(value)
            self.assertEqual(self.check(self.repo, 0), total)
        self.assertFalse(self.batch.records)
        self.assertEqual(before, self.git(self.repo, "worktree", "list", "--porcelain"))

    def test_dirty_submodule_cannot_prove_matching_edits(self):
        nested = self.home / "library"
        self.git(self.home, "clone", "-q", str(self.repo), str(nested))
        self.git(self.repo, "-c", "protocol.file.allow=always", "submodule", "add",
                 "-q", str(nested), "library")
        self.git(self.repo, "commit", "-qm", "pin library")
        self.base = self.git(self.repo, "rev-parse", "HEAD")
        self.batch = self.module["Batch"](self.repo, self.base)
        a = self.start("price", "one")
        self.git(a.tree, "-c", "protocol.file.allow=always", "submodule", "update", "-q", "--init")
        file = a.tree / "library/price"
        file.write_text("2")
        first = self.git(a.tree, "diff", "--submodule=short")
        file.write_text("3")
        self.assertIn("-dirty", first)
        self.assertEqual(first, self.git(a.tree, "diff", "--submodule=short"))
        self.git(a.tree, "config", "submodule.library.ignore", "all")
        (a.tree / "price").write_text("4")
        with self.assertRaises(ValueError):
            self.batch.pause(a, reason="expensive nested edits", necessary=True)
        self.assertEqual(file.read_text(), "3")
        file.write_text("1")
        self.batch.pause(a, reason="expensive tracked edit", necessary=True)
        file.write_text("5")
        with self.assertRaises(ValueError):
            self.batch.resume(a, authorized=True)
