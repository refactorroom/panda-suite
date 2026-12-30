"""Exercise the standalone Lead guard in real disposable Git worktrees."""

import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

from scripts.validate_worker import validate_brief

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "tests/fixtures/worker-isolation/check.py"


def grant(*owns, access="write", read=None, excluded=()):
    return dict(access=access, owns_paths=list(owns), excluded_paths=list(excluded),
                read_paths=list(owns if read is None else read))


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
        self.grants = {}

    def git(self, root, *args):
        return subprocess.check_output(["git", *args], cwd=root, env=self.env, text=True).strip()

    def start(self, unit, worker, *, review=False, scope=None):
        tree = self.home / worker
        branch = "workers/" + worker
        given = scope or grant(*([] if review else [unit]), access="read-only" if review else "write",
                               read=[unit])
        attempt = self.batch.reserve(unit, worker, tree, branch, review=review, authorized=True,
                                     grant=given)
        self.grants[attempt] = given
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
        return self.finish(attempt)

    def finish(self, attempt):
        return self.batch.finish(attempt, "passed", current_grant=self.grants[attempt])

    def join(self, *attempts):
        return self.batch.check_join(attempts, current_grants=self.grants)

    def project(self):
        """Rebase the fixture on a small tree with neighbouring directories."""
        for name in ("src/orders/total.ts", "src/orders/keep.ts", "src/orders/private/key.ts",
                     "src/orders-old/total.ts", "docs/guide.md"):
            file = self.repo / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(name + "\n" * 9)
        self.git(self.repo, "add", ".")
        self.git(self.repo, "commit", "-qm", "project")
        self.base = self.git(self.repo, "rev-parse", "HEAD")
        self.batch = self.module["Batch"](self.repo, self.base)

    def commit(self, tree, *args):
        self.git(tree, "add", "-A")
        self.git(tree, "commit", "-qm", "work", *args)
        return self.git(tree, "rev-parse", "HEAD")

    def refuse(self, attempt, reason, *paths):
        """The guard withholds the whole tip and keeps the attempt's evidence."""
        with self.assertRaisesRegex(ValueError, reason):
            self.finish(attempt)
        record = self.batch.records[attempt.worker]
        self.assertEqual(record["state"], "withheld")
        self.assertEqual(record["withheld"]["paths"], sorted(paths))
        self.assertNotIn("tip", record)
        with self.assertRaises(ValueError):
            self.join(attempt)
        self.assertTrue(attempt.tree.exists())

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
        self.assertEqual(self.join(a, b), [one, two])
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
        self.assertEqual(self.join(a, retry), [one, three])
        for tip in (one, three):
            self.git(good, "merge", "-q", "--no-edit", tip)
        self.assertEqual(self.check(good, 0), "8")
        proof = self.git(good, "rev-parse", "HEAD")
        self.git(self.repo, "merge", "-q", "--ff-only", proof)
        self.assertEqual(self.check(self.repo, 0), "8")
        with self.assertRaises(ValueError):
            self.join(a, retry)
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

    def test_grant_covers_every_delivered_path(self):
        self.project()
        text = (ROOT / "contracts/worker-contract.md").read_text().split("```")[1][4:]
        brief = dict(json.loads(text), access="write", read_paths=["src"], owns_paths=["src/orders"])
        parent = dict(brief, owns_paths=["src"])
        self.assertFalse(validate_brief(brief, parent, json.dumps(brief)))
        scope = grant(*brief["owns_paths"], read=["src", "docs"], excluded=["src/orders/private"])
        a = self.start("inside", "inside", scope=scope)
        (a.tree / "src/orders/total.ts").write_text("2")
        tip = self.commit(a.tree)
        self.assertEqual(self.finish(a), tip)
        self.assertEqual(self.join(a), [tip])
        for unit, path in [("sibling", "src/orders-old/total.ts"), ("excluded", "src/orders/private/key.ts"),
                           ("readonly", "docs/guide.md"), ("parent", "src/new.ts")]:
            with self.subTest(unit):
                b = self.start(unit, unit, scope=scope)
                (b.tree / "src/orders/total.ts").write_text("2")
                self.commit(b.tree)
                (b.tree / path).write_text("3")
                self.commit(b.tree)
                self.check(b.tree, 0)
                self.refuse(b, "outside grant", path)
        self.assertEqual(self.join(a), [tip])

    def test_every_kind_of_change_is_checked_at_both_ends(self):
        self.project()
        odd = "src/orders/ caf\u00e9\n\t\"x\" .ts"

        def link(path):
            path.unlink()
            path.symlink_to("/etc/hosts")

        def move(old, new):
            return lambda t: (t / old).rename(t / new)

        cases = [
            ("add", lambda t: (t / "src/orders/new.ts").write_text("1"), []),
            ("delete", lambda t: (t / "src/orders/keep.ts").unlink(), []),
            ("mode", lambda t: (t / "src/orders/keep.ts").chmod(0o755), []),
            ("link", lambda t: link(t / "src/orders/keep.ts"), []),
            ("odd", lambda t: (t / odd).write_text("1"), []),
            ("add-out", lambda t: (t / "docs/new.md").write_text("1"), ["docs/new.md"]),
            ("delete-out", lambda t: (t / "docs/guide.md").unlink(), ["docs/guide.md"]),
            ("mode-out", lambda t: (t / "docs/guide.md").chmod(0o755), ["docs/guide.md"]),
            ("link-out", lambda t: link(t / "docs/guide.md"), ["docs/guide.md"]),
            ("odd-out", lambda t: (t / "docs/a\nsrc").write_text("1"), ["docs/a\nsrc"]),
            ("move-out", move("src/orders/keep.ts", "docs/keep.ts"), ["docs/keep.ts"]),
            ("move-in", move("docs/guide.md", "src/orders/guide.md"), ["docs/guide.md"]),
        ]
        for detect in ("true", "false"):
            self.git(self.repo, "config", "diff.renames", detect)
            for name, edit, outside in cases if detect == "true" else cases[-2:]:
                with self.subTest(name, renames=detect):
                    a = self.start(name, name + detect, scope=grant("src/orders"))
                    edit(a.tree)
                    tip = self.commit(a.tree)
                    if outside:
                        self.refuse(a, "outside grant", *outside)
                    else:
                        self.assertEqual(self.finish(a), tip)

    def test_nested_repositories_and_colliding_names_stop_delivery(self):
        self.project()
        self.git(self.repo, "config", "core.ignorecase", "false")

        def entry(attempt, mode, blob, path):
            self.git(attempt.tree, "update-index", "--add", "--cacheinfo", mode, blob, path)
            self.git(attempt.tree, "commit", "-qm", "entry")

        a = self.start("nested", "nested", scope=grant("src/orders"))
        self.git(a.tree, "config", "diff.ignoreSubmodules", "all")
        entry(a, "160000", self.base, "src/orders/library")
        (a.tree / "src/orders/library").mkdir()
        self.refuse(a, "nested repository", "src/orders/library")
        self.git(self.repo, "config", "--unset", "diff.ignoreSubmodules")

        # Build colliding trees without relying on a case-sensitive filesystem.
        blob = self.git(self.repo, "rev-parse", self.base + ":price")
        module = self.module
        for name, path in [("case", "src/orders/Keep.ts"), ("folder", "src/Orders/total.ts")]:
            with self.subTest(name):
                b = self.start(name, name, scope=grant("src"))
                entry(b, "100644", blob, path)
                tip = self.git(b.tree, "rev-parse", "HEAD")
                with self.assertRaisesRegex(ValueError, "ambiguous path"):
                    module["check_scope"](b.tree, self.base, tip, [module["snapshot"](grant("src"))])
        hidden = module["snapshot"](grant("src", excluded=["src/caf\u00e9/key"]))
        for path in ("src/caf\u00e9/key", "src/CAFE\u0301/Key/x", "src/caf\u00e9"):
            self.assertFalse(module["permits"](hidden, path))
        self.assertFalse(module["permits"](hidden, "SRC/total.ts"))
        self.assertTrue(module["permits"](hidden, "src/caf\u00e9/keys"))

    def test_grant_must_be_present_exact_and_never_wider(self):
        self.project()
        given = grant("src/orders", read=["src"], excluded=["src/orders/private"])
        bad = [{}, [], "src", dict(given, extra=1), {k: v for k, v in given.items() if k != "excluded_paths"}]
        bad += [dict(given, access=x) for x in (None, "admin")]
        bad += [dict(given, owns_paths=x) for x in (
            None, "src/orders", [1], [""], ["/src"], ["src/"], ["."], ["src/../docs"], ["src//orders"],
            ["src/*"], [" src"], ["src\n"], ["cafe\u0301"], ["src", "SRC"])]
        bad.append(dict(given, access="read-only"))
        for item in bad:
            with self.subTest(item), self.assertRaises(ValueError):
                self.batch.reserve("bad", "bad", self.home / "bad", "bad", authorized=True, grant=item)
        with self.assertRaises(ValueError):
            self.batch.reserve("bad", "bad", self.home / "bad", "bad", authorized=True, review=True, grant=given)
        self.assertFalse(self.batch.records)

        a = self.start("orders", "one", scope=given)
        (a.tree / "src/orders/total.ts").write_text("2")
        tip = self.commit(a.tree)
        wider = [dict(given, owns_paths=["src"]), dict(given, excluded_paths=[]),
                 dict(given, read_paths=["src", "docs"])]
        for item in [None, *bad, *wider]:
            with self.subTest(item), self.assertRaises(ValueError):
                self.batch.finish(a, "passed", current_grant=item)
            self.assertEqual(self.batch.records["one"]["state"], "running")
        given["owns_paths"].append("docs")
        with self.assertRaisesRegex(ValueError, "altered grant"):
            self.finish(a)
        given["owns_paths"].remove("docs")
        self.assertEqual(self.finish(a), tip)
        for item in (None, {}, {a: None}, {a: wider[0]}):
            with self.subTest(item), self.assertRaises(ValueError):
                self.batch.check_join([a], current_grants=item)
        with self.assertRaises(ValueError):
            self.batch.delivery(a)
        self.assertEqual(self.join(a), [tip])

        # An attempt reserved without a grant can stop, but cannot deliver.
        path = self.home / "none"
        b = self.batch.reserve("none", "none", path, "none", authorized=True)
        self.git(self.repo, "worktree", "add", "-qb", "none", str(path), self.base)
        self.batch.start(b, authorized=True)
        with self.assertRaisesRegex(ValueError, "missing grant"):
            self.batch.finish(b, "passed", current_grant=given)
        self.batch.finish(b, "cancelled")

    def test_revocation_after_delivery_withholds_an_unchanged_tip(self):
        self.project()
        given = grant("src/orders", "docs")
        a = self.start("orders", "one", scope=given)
        (a.tree / "src/orders/total.ts").write_text("2")
        tip = self.commit(a.tree)
        self.finish(a)
        # Losing an unused path keeps the tip. It cannot be restored later.
        self.grants[a] = grant("src/orders")
        self.assertEqual(self.join(a), [tip])
        with self.assertRaisesRegex(ValueError, "altered grant"):
            self.batch.delivery(a, current_grant=given)
        self.grants[a] = grant("src/orders", excluded=["src/orders/total.ts"])
        with self.assertRaisesRegex(ValueError, "outside grant"):
            self.join(a)
        self.assertEqual(self.git(a.tree, "rev-parse", "HEAD"), tip)
        self.assertEqual(self.batch.records["one"]["withheld"]["tip"], tip)
        self.grants[a] = grant("src/orders")
        with self.assertRaises(ValueError):
            self.join(a)

    def test_each_changed_condition_yields_no_tip(self):
        self.project()
        r = self.start("review", "peer", review=True)
        self.assertEqual(self.finish(r), self.base)
        for unit, scope in (("reader", grant(access="read-only", read=["src"])), ("empty", grant(read=["src"]))):
            b = self.start(unit, unit, scope=scope)
            (b.tree / "src/orders/total.ts").write_text("2")
            self.commit(b.tree)
            self.refuse(b, "outside grant", "src/orders/total.ts")
        a = self.start("orders", "one", scope=grant("src/orders"))
        (a.tree / "src/orders/total.ts").write_text("2")
        tip = self.commit(a.tree)
        self.finish(a)

        def refused():
            for call in (lambda: self.join(a), lambda: self.batch.delivery(a, current_grant=self.grants[a])):
                with self.assertRaises(ValueError):
                    call()

        (a.tree / "src/orders/total.ts").write_text("3")
        refused()
        moved = self.commit(a.tree)
        refused()
        self.git(a.tree, "reset", "-q", "--hard", tip)
        self.git(a.tree, "switch", "-qc", "elsewhere")
        refused()
        self.git(a.tree, "switch", "-q", a.branch)
        self.assertEqual(self.join(a), [tip])
        forged = a._replace(base=moved)
        with self.assertRaises(ValueError):
            self.batch.check_join([forged], current_grants={forged: self.grants[a]})
        self.git(self.repo, "commit", "--allow-empty", "-qm", "base moved")
        refused()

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
                with self.assertRaisesRegex(ValueError, "live process"):
                    self.finish(a)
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
