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
                        LC_ALL="C", GIT_TERMINAL_PROMPT="0",
                        # One fixed second, so equal commits always collide instead of sometimes.
                        GIT_AUTHOR_DATE="@1700000000 +0000", GIT_COMMITTER_DATE="@1700000000 +0000")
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
        self.git(attempt.tree, "commit", "-qam", f"{attempt.unit} {attempt.worker}")
        return self.finish(attempt)

    def finish(self, attempt):
        return self.batch.finish(attempt, "passed", current_grant=self.grants[attempt])

    def join(self, *attempts):
        return self.batch.check_join(attempts, current_grants=self.grants)

    def combine(self, name, *tips):
        """Merge exact tips in a disposable tree, never in the target."""
        tree = self.home / name
        self.git(self.repo, "worktree", "add", "-qb", name, str(tree), self.base)
        for tip in tips:
            self.git(tree, "merge", "-q", "--no-edit", tip)
        return tree, self.git(tree, "rev-parse", "HEAD")

    def receipts(self, revision, **review):
        return dict(checks=dict(revision=revision, result="passed", reference="check.py"),
                    review=dict(dict(revision=revision, reviewer="fresh", verdict="PASS",
                                     reference="review-1"), **review))

    def combined(self, jobs, revision, **options):
        options = dict(dict(grants=self.grants, receipts=self.receipts(revision)), **options)
        return self.batch.check_combined(jobs, revision, **options)

    def credit(self, *jobs):
        return [self.batch.records[job.worker].get("integrated") for job in jobs]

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
        self.git(tree, "commit", "-qm", f"work {tree.name}", *args)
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

        # A committed .gitmodules can hide the nested repository from an ordinary diff.
        a = self.start("nested", "nested", scope=grant("src/orders", ".gitmodules"))
        (a.tree / ".gitmodules").write_text(
            '[submodule "library"]\n\tpath = src/orders/library\n\turl = ./x\n\tignore = all\n')
        self.git(a.tree, "add", ".gitmodules")
        entry(a, "160000", self.base, "src/orders/library")
        (a.tree / "src/orders/library").mkdir()
        self.refuse(a, "nested repository", "src/orders/library")
        module = self.module
        # Also from the worker's own tree, where that .gitmodules is in force.
        with self.assertRaisesRegex(ValueError, "nested repository"):
            module["check_scope"](a.tree, self.base, self.git(a.tree, "rev-parse", "HEAD"),
                                  [module["snapshot"](grant("src/orders", ".gitmodules"))])

        # Build colliding trees without relying on a case-sensitive filesystem.
        blob = self.git(self.repo, "rev-parse", self.base + ":price")
        for name, path in [("case", "src/orders/Keep.ts"), ("folder", "src/Orders/total.ts")]:
            with self.subTest(name):
                b = self.start(name, name, scope=grant("src"))
                entry(b, "100644", blob, path)
                tip = self.git(b.tree, "rev-parse", "HEAD")
                with self.assertRaisesRegex(ValueError, "ambiguous path"):
                    module["check_scope"](b.tree, self.base, tip, [module["snapshot"](grant("src"))])
                # Removing one of two colliding names is just as ambiguous.
                with self.assertRaisesRegex(ValueError, "ambiguous path"):
                    module["check_scope"](b.tree, tip, self.base, [module["snapshot"](grant("src"))])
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

    def test_failed_member_blocks_joint_credit_until_a_fresh_retry_combines(self):
        a, b = self.start("price", "one"), self.start("quantity", "two")
        one = self.deliver(a, 4)
        (b.tree / "quantity").write_text("2")
        (b.tree / "price").write_text("5")
        stray = self.commit(b.tree)
        self.refuse(b, "outside grant", "price")
        kept = self.batch.records["two"]["withheld"]
        self.assertEqual((kept["owner"], kept["tree"], kept["branch"], kept["base"], kept["tip"]),
                         ("two", b.tree, b.branch, self.base, stray))
        self.assertEqual(set(kept["changes"]), {"price", "quantity"})
        _, revision = self.combine("early", one)
        with self.assertRaises(ValueError):
            self.combined([a, b], revision)
        self.assertEqual(self.credit(a, b), [None, None])

        # An unrelated unit continues and can be credited on its own.
        other = self.start("notes", "notes", scope=grant("notes"))
        self.assertEqual(self.join(a), [one])
        (other.tree / "notes").write_text("1")
        self.commit(other.tree)
        _, alone = self.combine("alone", self.finish(other))
        self.combined([other], alone)
        self.assertEqual(self.credit(other, a), [alone, None])

        with self.assertRaises(ValueError):
            self.start("quantity", "two")
        retry = self.start("quantity", "three")
        self.assertEqual((retry.attempt, (retry.tree / "quantity").read_text()), (2, "1"))
        three = self.deliver(retry, 3)
        tree, bad = self.combine("bad", one, three)
        self.check(tree, 1)
        failed = self.receipts(bad)
        failed["checks"]["result"] = "failed"
        with self.assertRaisesRegex(ValueError, "unverified checks"):
            self.combined([a, retry], bad, receipts=failed)
        self.assertEqual(self.credit(a, retry), [None, None])

        last = self.start("quantity", "four")
        with self.assertRaisesRegex(ValueError, "superseded"):
            self.join(a, retry)
        four = self.deliver(last, 2)
        tree, good = self.combine("good", one, four)
        self.check(tree, 0)
        self.assertEqual(set(self.combined([a, last], good)), {"price", "quantity"})
        self.assertEqual(self.credit(a, last, retry), [good, good, None])
        self.assertEqual(self.batch.records["two"]["withheld"], kept)
        self.assertEqual(self.git(b.tree, "rev-parse", "HEAD"), stray)

    def test_combination_needs_exact_tips_and_receipts(self):
        a, b = self.start("price", "one"), self.start("quantity", "two")
        one, two = self.deliver(a, 4), self.deliver(b, 2)
        tree, good = self.combine("good", one, two)
        _, partial = self.combine("partial", one)
        self.git(self.repo, "worktree", "add", "-qb", "dropped", str(self.home / "dropped"), one)
        self.git(self.home / "dropped", "merge", "-q", "--no-edit", "-s", "ours", two)
        dropped = self.git(self.home / "dropped", "rev-parse", "HEAD")
        for revision in (partial, dropped, good[:12], "good", "--all", None, self.git(tree, "rev-parse", "HEAD:")):
            with self.subTest(revision), self.assertRaises(ValueError):
                self.combined([a, b], revision)
        with self.assertRaisesRegex(ValueError, "incomplete combination"):
            self.combined([a, b], dropped)
        old = self.receipts(partial)
        cases = [None, {}, {"checks": self.receipts(good)["checks"]}, {"review": self.receipts(good)["review"]},
                 dict(self.receipts(good), checks=old["checks"]), dict(self.receipts(good), review=old["review"]),
                 self.receipts(good, verdict="CHANGES_REQUIRED"), self.receipts(good, reference=" ")]
        cases += [self.receipts(good, reviewer=x) for x in (None, "", "one", "two", "One", "TWO")]
        for item in cases:
            with self.subTest(item), self.assertRaises(ValueError):
                self.combined([a, b], good, receipts=item)
            self.assertEqual(self.credit(a, b), [None, None])
        self.combined([a, b], good)
        self.assertEqual(self.credit(a, b), [good, good])
        with self.assertRaisesRegex(ValueError, "unverified review"):
            self.combined([a, b], good, receipts=self.receipts(good, verdict="CHANGES_REQUIRED"))
        self.assertEqual(self.credit(a, b), [None, None])
        self.combined([a, b], good)
        self.grants[b] = grant("quantity", excluded=["quantity"])
        with self.assertRaisesRegex(ValueError, "outside grant"):
            self.combined([a, b], good)
        self.assertEqual(self.credit(a, b), [None, None])

    def test_losing_one_member_withdraws_the_whole_credit(self):
        def revoke(jobs):
            self.grants[jobs[1]] = grant("quantity", excluded=["quantity"])

        def by_join(jobs, good):
            revoke(jobs)
            self.join(*jobs)

        def by_delivery(jobs, good):
            revoke(jobs)
            self.batch.delivery(jobs[1], current_grant=self.grants[jobs[1]])

        def by_reversed_combination(jobs, good):
            self.batch.records[jobs[1].worker]["state"] = "withheld"
            self.combined(jobs[::-1], good)

        def by_retry(jobs, good):
            self.start("quantity", "retry")
            with self.assertRaisesRegex(ValueError, "superseded attempt"):
                self.join(*jobs)
            self.batch.delivery(jobs[1], current_grant=self.grants[jobs[1]])

        def by_dirty_member(jobs, good):
            (jobs[1].tree / "quantity").write_text("3")
            self.join(*jobs)

        def by_changed_tip(jobs, good):
            (jobs[1].tree / "quantity").write_text("3")
            self.commit(jobs[1].tree)
            self.batch.delivery(jobs[1], current_grant=self.grants[jobs[1]])

        def by_deleted_worktree(jobs, good):
            self.git(self.repo, "worktree", "remove", str(jobs[1].tree))
            self.join(*jobs)

        for number, lose in enumerate((by_join, by_delivery, by_reversed_combination, by_retry,
                                       by_dirty_member, by_changed_tip, by_deleted_worktree)):
            with self.subTest(lose.__name__):
                self.batch = self.module["Batch"](self.repo, self.base)
                a, b, other = (self.start(unit, f"{unit}{number}") for unit in ("price", "quantity", "notes"))
                (other.tree / "notes").write_text("1")
                self.commit(other.tree)
                _, good = self.combine(f"good{number}", self.deliver(a, 4), self.deliver(b, 2))
                _, alone = self.combine(f"alone{number}", self.finish(other))
                self.combined([a, b], good)
                self.combined([other], alone)
                with self.assertRaises((ValueError, OSError, subprocess.SubprocessError)):
                    lose([a, b], good)
                self.assertEqual(self.credit(a, b, other), [None, None, alone])

    def test_one_failure_never_hides_a_changed_worktree(self):
        for number, hide in enumerate(("superseded", "review worktree")):
            with self.subTest(hide):
                self.batch = self.module["Batch"](self.repo, self.base)
                a, b = (self.start(unit, f"{unit}{number}") for unit in ("price", "quantity"))
                one, two = self.deliver(a, 4), self.deliver(b, 2)
                if hide == "superseded":
                    other, message = b, "superseded attempt"
                    partner = self.start("quantity", "newer")
                    two = self.deliver(partner, 2)
                else:
                    # A review joins no batch, so only its own failure can hide the other.
                    other, message = self.start("review", "peer", review=True), "retain changed worktree"
                    partner = b
                    self.finish(other)
                    (other.tree / "notes").write_text("2")
                _, good = self.combine(f"hidden{number}", one, two)
                self.combined([a, partner], good)
                (a.tree / "price").write_text("9")
                with self.assertRaisesRegex(ValueError, message):
                    self.join(other, a)
                self.assertEqual(self.credit(a, partner), [None, None])

    def test_same_access_in_another_order_keeps_credit(self):
        self.project()
        a = self.start("price", "one")
        b = self.start("quantity", "two", scope=grant("quantity", "src"))
        _, good = self.combine("good", self.deliver(a, 4), self.deliver(b, 2))
        self.combined([a, b], good)
        self.grants[b] = grant("src", "quantity")
        self.join(a, b)
        self.assertEqual(self.credit(a, b), [good, good])

    def test_moved_base_withdraws_credit(self):
        a, b = self.start("price", "one"), self.start("quantity", "two")
        _, good = self.combine("good", self.deliver(a, 4), self.deliver(b, 2))
        self.combined([a, b], good)
        self.git(self.repo, "commit", "--allow-empty", "-qm", "base moved")
        with self.assertRaisesRegex(ValueError, "base moved"):
            self.batch.delivery(a, current_grant=self.grants[a])
        self.assertEqual(self.credit(a, b), [None, None])

    def test_narrowed_grant_withdraws_combined_only_changes(self):
        self.project()
        a = self.start("price", "one", scope=grant("price", "src"))
        b = self.start("quantity", "two")
        tree, _ = self.combine("resolution", self.deliver(a, 3), self.deliver(b, 2))
        (tree / "src/merge").write_text("resolution")
        revision = self.commit(tree)
        self.combined([a, b], revision)
        self.join(a, b)
        self.assertEqual(self.credit(a, b), [revision, revision])
        # Neither member's own tip touches the revoked path. Only the combination does.
        self.grants[a] = grant("price", "src", excluded=["src/merge"])
        self.join(a, b)
        self.assertEqual(self.credit(a, b), [None, None])
        with self.assertRaisesRegex(ValueError, "outside grant"):
            self.combined([a, b], revision)

    def test_failed_batch_is_never_credited_in_parts(self):
        a, b, other = (self.start(unit, unit + "1") for unit in ("price", "quantity", "notes"))
        (other.tree / "notes").write_text("1")
        self.commit(other.tree)
        one, two, three = self.deliver(a, 4), self.deliver(b, 2), self.finish(other)
        self.join(a, b)
        _, alone = self.combine("alone", one)
        with self.assertRaisesRegex(ValueError, "incomplete batch"):
            self.combined([a], alone)
        _, good = self.combine("good", one, two)
        self.combined([a, b], good)
        self.grants[b] = grant("quantity", excluded=["quantity"])
        with self.assertRaisesRegex(ValueError, "outside grant"):
            self.join(a, b)
        with self.assertRaisesRegex(ValueError, "incomplete batch"):
            self.combined([a], alone)
        self.assertEqual(self.credit(a, b), [None, None])

        # Other units stay independent, and a corrected or larger batch still counts.
        _, separate = self.combine("separate", three)
        self.combined([other], separate)
        retry = self.start("quantity", "again")
        _, all_three = self.combine("all", one, self.deliver(retry, 2), three)
        self.combined([a, retry, other], all_three)
        self.assertEqual(self.credit(a, retry, other), [all_three] * 3)
        for jobs in (None, [], [None], iter([a]), [a._replace(attempt=9)]):
            with self.assertRaises(ValueError):
                self.combined(jobs, alone)

    def test_declared_batch_survives_a_failure_before_any_join(self):
        self.batch.declare_joint(["price", "quantity"])
        a, b = self.start("price", "one"), self.start("quantity", "two")
        one = self.deliver(a, 4)
        (b.tree / "price").write_text("5")
        self.commit(b.tree)
        self.refuse(b, "outside grant", "price")
        _, alone = self.combine("alone", one)
        with self.assertRaisesRegex(ValueError, "incomplete batch"):
            self.combined([a], alone)
        self.assertEqual(self.credit(a, b), [None, None])
        retry = self.start("quantity", "three")
        _, good = self.combine("good", one, self.deliver(retry, 2))
        self.combined([a, retry], good)
        self.assertEqual(self.credit(a, retry), [good, good])
        for units in (None, "price", [], ["price"], ["price", "price"], ["price", " "], ["price", 1]):
            with self.subTest(units), self.assertRaisesRegex(ValueError, "ambiguous batch"):
                self.batch.declare_joint(units)

    def test_mistaken_calls_neither_lock_units_nor_drop_credit(self):
        a, b, c = (self.start(unit, unit + "1") for unit in ("price", "quantity", "notes"))
        (c.tree / "notes").write_text("1")
        self.commit(c.tree)
        one, two, three = self.deliver(a, 4), self.deliver(b, 2), self.finish(c)
        _, good = self.combine("good", one, two)
        _, alone = self.combine("alone", three)
        self.combined([a, b], good)
        self.combined([c], alone)
        look = self.start("look", "reader", review=True)
        self.finish(look)
        for call in (lambda: self.batch.check_join([a, c], current_grants={}),
                     lambda: self.combined([a, b, c], "0" * 40),
                     lambda: self.combined([a, b, c], good, grants={a: self.grants[a], b: self.grants[b]}),
                     lambda: self.combined([a], good), lambda: self.combined([a, b, look], good)):
            with self.assertRaises(ValueError):
                call()
            self.assertEqual(self.credit(a, b, c), [good, good, alone])
        self.combined([a, b], good)
        self.join(a, b)
        self.assertEqual(self.credit(a, b, c), [good, good, alone])

        # A real wider batch replaces the narrower results.
        self.join(a, b, c)
        self.assertEqual(self.credit(a, b, c), [None] * 3)
        _, wide = self.combine("wide", one, two, three)
        self.combined([a, b, c], wide)
        self.join(b, c)
        self.assertEqual(self.credit(a, b, c), [wide] * 3)
        with self.assertRaisesRegex(ValueError, "incomplete batch"):
            self.combined([a, b], good)
        with self.assertRaisesRegex(ValueError, "already used"):
            self.start("extra", "PRICE1")

    def test_mistaken_combination_still_keeps_a_revocation(self):
        for number, partial in enumerate((False, True)):
            with self.subTest(partial=partial):
                self.batch = self.module["Batch"](self.repo, self.base)
                a, b = self.start("price", f"one{number}"), self.start("quantity", f"two{number}")
                one, two = self.deliver(a, 4), self.deliver(b, 2)
                _, good = self.combine(f"good{number}", one, two)
                self.combined([a, b], good)
                original = self.grants[b]
                self.grants[b] = grant("quantity", excluded=["quantity"])
                with self.assertRaisesRegex(ValueError, "outside grant"):
                    self.combined([b] if partial else [a, b], good if partial else "0" * 40)
                self.assertEqual(self.credit(a, b), [None, None])
                with self.assertRaises(ValueError):
                    self.batch.delivery(b, current_grant=original)

        # A first combination that fails on scope also marks its units as joint.
        self.batch = self.module["Batch"](self.repo, self.base)
        a, b = self.start("price", "left"), self.start("quantity", "right")
        one = self.deliver(a, 4)
        _, both = self.combine("both", one, self.deliver(b, 2))
        self.grants[b] = grant("quantity", excluded=["quantity"])
        with self.assertRaisesRegex(ValueError, "outside grant"):
            self.combined([a, b], both)
        _, alone = self.combine("only", one)
        with self.assertRaisesRegex(ValueError, "incomplete batch"):
            self.combined([a], alone)

    def test_lost_member_marks_the_batch_even_when_another_grant_is_missing(self):
        for number, already in enumerate((False, True)):
            with self.subTest(already=already):
                self.batch = self.module["Batch"](self.repo, self.base)
                a, b = self.start("price", f"one{number}"), self.start("quantity", f"two{number}")
                one = self.deliver(a, 4)
                _, both = self.combine(f"pair{number}", one, self.deliver(b, 2))
                _, alone = self.combine(f"alone{number}", one)
                revoked = grant("quantity", excluded=["quantity"])
                if already:
                    with self.assertRaisesRegex(ValueError, "outside grant"):
                        self.batch.delivery(b, current_grant=revoked)
                with self.assertRaises(ValueError):
                    self.combined([a, b], both, grants={} if already else {b: revoked})
                self.assertEqual(self.batch.records[b.worker]["state"], "withheld")
                with self.assertRaisesRegex(ValueError, "incomplete batch"):
                    self.combined([a], alone)
                self.assertEqual(self.credit(a, b), [None, None])
                retry = self.start("quantity", f"again{number}")
                _, good = self.combine(f"retry{number}", one, self.deliver(retry, 2))
                self.combined([a, retry], good)
                self.assertEqual(self.credit(a, retry), [good, good])
                # The replaced attempt is history. Naming it by mistake costs nothing.
                with self.assertRaises(ValueError):
                    self.combined([a, b], good, grants={})
                self.assertEqual(self.credit(a, retry), [good, good])

        for number, (result, grants) in enumerate((("failed", {}), ("cancelled", {}), ("failed", None))):
            with self.subTest(result=result, grants=grants):
                self.batch = self.module["Batch"](self.repo, self.base)
                a, b = self.start("price", f"left{number}"), self.start("quantity", f"right{number}")
                _, alone = self.combine(f"left-only{number}", self.deliver(a, 4))
                self.batch.finish(b, result)
                with self.assertRaises(ValueError):
                    self.batch.check_join([a, b], current_grants=grants)
                with self.assertRaisesRegex(ValueError, "incomplete batch"):
                    self.combined([a], alone)

    def test_every_check_keeps_a_revocation(self):
        a, b, c = self.start("price", "one"), self.start("quantity", "two"), self.start("notes", "three")
        revoked = grant("price", excluded=["price"])
        original = self.grants[a]
        (a.tree / "price").write_text("4")
        self.commit(a.tree)
        (a.tree / "price").write_text("dirty")
        self.grants[a] = revoked
        with self.assertRaisesRegex(ValueError, "unverified delivery"):
            self.finish(a)
        self.git(a.tree, "checkout", "-q", "price")
        self.grants[a] = original
        with self.assertRaisesRegex(ValueError, "altered grant"):
            self.finish(a)

        (c.tree / "notes").write_text("1")
        self.commit(c.tree)
        _, good = self.combine("good", self.deliver(b, 2), self.finish(c))
        self.combined([b, c], good)
        self.git(self.repo, "merge", "-q", "--ff-only", good)
        with self.assertRaisesRegex(ValueError, "outside grant"):
            self.batch.delivery(b, current_grant=grant("quantity", excluded=["quantity"]))
        self.assertEqual(self.credit(b, c), [None, None])

    def test_revocation_counts_even_when_another_member_stops_the_join(self):
        a = self.start("price", "one", scope=grant("price", read=[]))
        b, c = self.start("quantity", "two"), self.start("notes", "three")
        (c.tree / "notes").write_text("1")
        self.commit(c.tree)
        self.deliver(a, 4), self.deliver(b, 2), self.finish(c)
        original = self.grants[b]
        (a.tree / "price").write_text("dirty")
        self.grants[b] = grant("quantity", excluded=["quantity"])
        with self.assertRaises(ValueError):
            self.join(a, b)
        self.git(a.tree, "checkout", "-q", "price")
        self.grants[b] = original
        with self.assertRaises(ValueError):
            self.join(a, b)
        self.assertEqual(self.batch.records["two"]["state"], "withheld")

        # A refusal of the first member's own grant does not hide the second one either.
        with self.assertRaisesRegex(ValueError, "missing grant"):
            self.batch.check_join([a, c], current_grants={c: grant(read=["notes"])})
        self.assertEqual(self.batch.records["three"]["state"], "withheld")

        # Owned work may become read-only, but never owned again.
        self.grants[a] = grant(read=["price"])
        with self.assertRaisesRegex(ValueError, "outside grant"):
            self.join(a)

    def test_finish_rechecks_the_tree_and_its_history(self):
        a = self.start("price", "one")
        (a.tree / "price").write_text("4")
        tip = self.commit(a.tree)

        def refused(reason):
            with self.assertRaisesRegex(ValueError, reason):
                self.finish(a)
            self.assertEqual(self.batch.records["one"]["state"], "running")

        for name in ("quantity", "extra"):
            (a.tree / name).write_text("dirty")
            refused("unverified delivery")
            self.git(a.tree, "reset", "-q", "--hard")
            self.git(a.tree, "clean", "-fdq")

        # Shared settings written by a worker cannot hide edits or run its command.
        ran = self.home / "ran"
        hook = self.home / "monitor"
        hook.write_text(f"#!/bin/sh\ntouch '{ran}'\nprintf 'token\\0'\n")
        hook.chmod(0o755)
        self.git(a.tree, "config", "core.fsmonitor", str(hook))
        self.git(a.tree, "status")
        self.assertTrue(ran.exists())
        ran.unlink()
        (a.tree / "quantity").write_text("hidden")
        refused("unverified delivery")
        self.assertFalse(ran.exists())
        self.git(a.tree, "config", "--unset", "core.fsmonitor")
        self.git(a.tree, "reset", "-q", "--hard")
        self.git(a.tree, "config", "core.fileMode", "false")
        (a.tree / "quantity").chmod(0o755)
        self.assertEqual(self.git(a.tree, "status", "--porcelain"), "")
        refused("unverified delivery")
        self.git(a.tree, "config", "core.fileMode", "true")
        (a.tree / "quantity").chmod(0o644)

        self.git(self.repo, "worktree", "lock", str(a.tree))
        refused("busy worktree")
        self.git(self.repo, "worktree", "unlock", str(a.tree))

        # The same files without the pinned history are another delivery, graft or not.
        orphan = self.git(a.tree, "commit-tree", tip + "^{tree}", "-m", "orphan")
        self.git(a.tree, "reset", "-q", "--hard", orphan)
        refused("cannot verify")
        grafts = self.repo / ".git/info/grafts"
        grafts.parent.mkdir(exist_ok=True)
        grafts.write_text(f"{orphan} {self.base}\n")
        self.git(a.tree, "merge-base", "--is-ancestor", self.base, orphan)
        refused("cannot verify")
        grafts.unlink()
        self.git(a.tree, "reset", "-q", "--hard", tip)

        self.git(self.repo, "commit", "-q", "--allow-empty", "-m", "moved")
        refused("base moved")
        self.git(self.repo, "reset", "-q", "--hard", self.base)
        self.assertEqual(self.finish(a), tip)

    def test_combination_excludes_squashes_reviews_and_withheld_history(self):
        a, b, c = self.start("price", "one"), self.start("quantity", "two"), self.start("notes", "three")
        tree, good = self.combine("good", self.deliver(a, 4), self.deliver(b, 2))
        squash = self.git(tree, "commit-tree", good + "^{tree}", "-p", self.base, "-m", "squash")
        self.assertEqual(self.git(tree, "diff", good, squash), "")
        with self.assertRaises(ValueError):
            self.combined([a, b], squash)

        look = self.start("look", "reader", review=True)
        self.finish(look)
        with self.assertRaisesRegex(ValueError, "review is not a delivery"):
            self.combined([a, b, look], good)
        self.join(a, b, look)
        self.batch.prior_workers.add("earlier")
        for name in ("reader", "earlier"):
            with self.assertRaisesRegex(ValueError, "not independent"):
                self.combined([a, b], good, receipts=self.receipts(good, reviewer=name))

        (c.tree / "price").write_text("9")
        stray = self.commit(c.tree)
        self.refuse(c, "outside grant", "price")
        self.git(tree, "merge", "-q", "--no-edit", "-s", "ours", stray)
        tainted = self.git(tree, "rev-parse", "HEAD")
        self.assertEqual(self.git(tree, "diff", good, tainted), "")
        with self.assertRaisesRegex(ValueError, "withheld work"):
            self.combined([a, b], tainted)
        self.assertEqual(self.credit(a, b), [None, None])
        self.combined([a, b], good)

    def test_removing_a_nested_repository_stops_delivery(self):
        self.git(self.repo, "update-index", "--add", "--cacheinfo", f"160000,{self.base},price-lib")
        self.git(self.repo, "commit", "-qm", "nested")
        self.base = self.git(self.repo, "rev-parse", "HEAD")
        self.batch = self.module["Batch"](self.repo, self.base)
        a = self.start("price", "one", scope=grant("price-lib"))
        self.git(a.tree, "rm", "-q", "--cached", "price-lib")
        if (a.tree / "price-lib").exists():
            (a.tree / "price-lib").rmdir()
        self.git(a.tree, "commit", "-qm", "remove")
        self.refuse(a, "unverified nested repository", "price-lib")

    def test_conflict_outside_the_grants_waits_for_separate_authority(self):
        self.project()
        shared = "src/orders/total.ts"
        a = self.start("left", "one", scope=grant(shared))
        b = self.start("right", "two", scope=grant(shared))
        tips = []
        for job, value in ((a, "left"), (b, "right")):
            (job.tree / shared).write_text(value)
            self.commit(job.tree)
            tips.append(self.finish(job))
        tree, _ = self.combine("trial", tips[0])
        with self.assertRaises(subprocess.CalledProcessError):
            self.git(tree, "merge", "-q", "--no-edit", tips[1])
        self.assertEqual(self.git(tree, "diff", "--name-only", "--diff-filter=U"), shared)
        before = self.git(self.repo, "status", "--porcelain")

        # Resolving inside the shared grant needs no new authority.
        (tree / shared).write_text("both")
        inside = self.commit(tree)
        self.combined([a, b], inside)

        # A resolution that also needs a third file does, whatever the review says.
        (tree / "docs/guide.md").write_text("both")
        outside = self.commit(tree)
        with self.assertRaisesRegex(ValueError, "outside grant"):
            self.combined([a, b], outside)
        self.assertEqual(self.credit(a, b), [None, None])
        extra = grant("docs/guide.md")
        for bad in (grant("docs/other.md"), grant(access="read-only", read=["docs/guide.md"]), {}):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.combined([a, b], outside, extra_grant=bad)
        for name in ("checks", "review"):
            stale = dict(self.receipts(outside), **{name: self.receipts(inside)[name]})
            with self.subTest(name), self.assertRaisesRegex(ValueError, "unverified " + name):
                self.combined([a, b], outside, extra_grant=extra, receipts=stale)
        self.assertEqual(self.credit(a, b), [None, None])
        self.assertIn("docs/guide.md", self.combined([a, b], outside, extra_grant=extra))
        self.assertEqual(self.credit(a, b), [outside, outside])
        self.assertEqual(before, self.git(self.repo, "status", "--porcelain"))
        self.assertEqual(self.git(self.repo, "rev-parse", "HEAD"), self.base)

    def test_refusal_changes_nothing_and_grants_no_cleanup(self):
        self.project()
        a = self.start("orders", "one", scope=grant("src/orders"))
        (a.tree / "docs/guide.md").write_text("2")
        tip = self.commit(a.tree)

        def state():
            return [self.git(self.repo, *x) for x in (
                ("rev-parse", "HEAD"), ("status", "--porcelain", "--ignored"), ("for-each-ref",),
                ("worktree", "list", "--porcelain"))] + [self.git(a.tree, "status", "--porcelain", "--ignored")]

        before = state()
        self.refuse(a, "outside grant", "docs/guide.md")
        with self.assertRaises(ValueError):
            self.combined([a], tip, extra_grant=grant("docs"))
        with self.assertRaises(ValueError):
            self.batch.check_cleanup(a, self.base, authorized=True, stopped=True)
        self.assertEqual(before, state())

    def test_documented_manual_check_matches_the_guard(self):
        skill = self.home / "installed/panda-lead"
        pointer = " ".join((skill / "references/handoff.md").read_text().split())
        self.assertIn("rules in optional scripts/isolation.py, by hand if needed, or withhold", pointer)
        rules = self.module["__doc__"]
        self.assertIn("or withhold integration", rules)
        command = next(x for x in rules.split("`") if x.startswith("git diff-tree"))
        self.project()
        a = self.start("orders", "one", scope=grant("src/orders"))
        (a.tree / "src/orders/keep.ts").rename(a.tree / "docs/keep.ts")
        tip = self.commit(a.tree)
        listing = subprocess.check_output(["sh", "-c", command], cwd=a.tree, text=True,
                                          env=dict(self.env, BASE=self.base, TIP=tip))
        paths = listing.split("\0")[1::2]
        self.assertEqual(sorted(paths), ["docs/keep.ts", "src/orders/keep.ts"])
        self.refuse(a, "outside grant", *[p for p in paths if not p.startswith("src/orders/")])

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
