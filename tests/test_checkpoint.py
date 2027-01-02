import copy
import hashlib
import json
import os
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.checkpoint import (
    BINDINGS_REQUIRED,
    binding_status,
    read_json,
    reconcile,
    review_trace,
    save,
    validate_checkpoint,
)


class Checkpoint(unittest.TestCase):
    def test_roundtrip(self):
        graph = read_json(Path("tests/fixtures/plans/diamond.json"))
        data = (
            "".join(
                f"- [ ] {r['id']} — {r['title']}\n  {r['acceptance'][0]}\n" for r in graph["tasks"]
            )
            + "## Task graph\n```json\n"
            + json.dumps(graph)
            + "\n```"
        ).encode()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            (root / ".gitignore").write_text("/.panda-suite/\n")
            (root / "plan.md").write_bytes(data)
            record = read_json(Path("tests/fixtures/checkpoints/partial.json"))
            record["plan_hash"] = hashlib.sha256(data).hexdigest()
            with self.assertRaises(PermissionError):
                save(record, data, root)
            p = save(record, data, root, authorized=True, redacted=True)
            loaded = read_json(p)
            self.assertEqual(validate_checkpoint(loaded, data, root), [])
            for mutation in [
                dict(schema_version=9),
                dict(plan_path="../plan.md"),
                dict(completed=["T2"]),
                dict(completed=["T5"]),
                dict(evidence=[]),
                dict(blocked=["T1"]),
            ]:
                self.assertTrue(validate_checkpoint(dict(loaded, **mutation), data, root))
            self.assertTrue(validate_checkpoint(loaded, data + b" ", root))
            self.assertEqual(reconcile(loaded, dict(record, graph=graph, passes=[]))[1], ["T1"])
            proof = loaded["evidence"][0]
            for extra in [
                dict(proof, result="fail"),
                dict(proof, criterion="integration", result="pending"),
            ]:
                self.assertTrue(
                    validate_checkpoint(dict(loaded, evidence=[extra, proof]), data, root)
                )
            self.assertTrue(validate_checkpoint(dict(loaded, joint_tasks=["T1"]), data, root))
            self.assertFalse(
                validate_checkpoint(
                    dict(
                        loaded,
                        joint_tasks=["T1"],
                        evidence=[proof, dict(proof, criterion="integration")],
                    ),
                    data,
                    root,
                )
            )
            self.assertFalse((root / "untrusted").exists())

            pair = dict(
                loaded,
                completed=["T1", "T2"],
                joint_tasks=["T1", "T2"],
                evidence=[
                    proof,
                    dict(proof, criterion="integration"),
                    dict(proof, task="T2", criterion="A2", revision="other"),
                    dict(proof, task="T2", criterion="integration", revision="other"),
                ],
            )
            self.assertIn(
                "joint tasks must share a combined revision", validate_checkpoint(pair, data, root)
            )
            (root / "src").symlink_to(root)
            self.assertTrue(validate_checkpoint(loaded, data, root))

    def test_reopen(self):
        graph = read_json(Path("tests/fixtures/plans/diamond.json"))
        record = read_json(Path("tests/fixtures/checkpoints/partial.json"))
        record.update(completed=["T1", "T2", "T3", "T4"], plan_hash="a" * 64,
                      snapshot_id="s1")
        current = dict(
            record,
            graph=graph,
            passes=["T1", "T3", "T4"],
            project_verified=True,
            scope_verified=True,
        )
        self.assertEqual(reconcile(record, current)[1], ["T2", "T4"])
        for k in (
            "project_verified",
            "scope_verified",
            "plan_hash",
            "decisions",
            "modified_files",
            "base_revision",
        ):
            self.assertEqual(reconcile(record, dict(current, **{k: False}))[1], record["completed"])

        self.assertEqual(
            reconcile(dict(record, joint_tasks=["T3"]), current)[1], ["T2", "T3", "T4"]
        )
        batch = dict(record, joint_tasks=["T2", "T3"])
        complete = dict(current, passes=record["completed"], integration_passes=["T2", "T3"])
        self.assertEqual(reconcile(batch, complete)[1], [])
        self.assertEqual(
            reconcile(batch, dict(complete, integration_passes=["T2"]))[1], ["T2", "T3", "T4"]
        )
        link = dict(
            plan_hash="a" * 64, task="T2", criterion="A2", requirement="R2", location="spec.md"
        )
        trace = review_trace(batch, dict(complete, links=[link, dict(link, plan_hash="old")]))
        self.assertEqual(trace["trace"][1]["links"], [link])

        for value in ("pending", "self", "incomplete"):
            trace = review_trace(dict(record, review=value), current)
            self.assertEqual(trace["review"], value)
            self.assertIsNone(trace["links"])
            self.assertFalse(trace["last_check_complete"])


class BatchResume(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.graph = read_json(Path("tests/fixtures/plans/diamond-v2.json"))
        self.data = (
            "".join(f"- [ ] {r['id']} — {r['title']}\n  {r['acceptance'][0]}\n"
                    for r in self.graph["tasks"])
            + "## Task graph\n```json\n" + json.dumps(self.graph) + "\n```"
        ).encode()
        (self.root / "plan.md").write_bytes(self.data)
        template = read_json(Path("tests/fixtures/checkpoints/partial.json"))
        proof = template["evidence"][0]
        evidence = [
            dict(proof, task=t["id"], criterion=c, revision="combined")
            for t in self.graph["tasks"]
            for c in t["acceptance"] + (["integration"] if t["id"] in "BC" else [])
        ]
        self.record = dict(template, snapshot_id="s1", completed=list("ABCD"),
                           joint_tasks=["B", "C"], evidence=evidence,
                           plan_hash=hashlib.sha256(self.data).hexdigest())
        self.current = dict(self.record, graph=self.graph, passes=list("ABCD"),
                            project_verified=True, scope_verified=True,
                            integration_passes=["B", "C"], integration_revision="combined")

    def test_exact_plan_and_batch(self):
        def check(record):
            return validate_checkpoint(record, self.data, self.root)

        self.assertEqual(check(self.record), [])
        proof = self.record["evidence"]
        for edit in (dict(completed=["A", "B"]), dict(joint_tasks=["B"]),
                     dict(evidence=[e for e in proof if e["criterion"] != "integration"]),
                     dict(evidence=[dict(e, revision="old") if e["task"] == "B" else e for e in proof]),
                     dict(evidence=[dict(e, result="fail") if e["criterion"] == "integration" else e for e in proof])):
            self.assertTrue(check(dict(self.record, **edit)))
        (self.root / "plan.md").write_bytes(self.data + b"\n")
        self.assertTrue(check(self.record))
        self.assertTrue(validate_checkpoint(self.record, self.data + b"\n", self.root))

    def test_reject_conflicting_batch_and_early_consumer(self):
        changed = self.data.replace(b"db:shipping", b"database:BILLING")
        (self.root / "plan.md").write_bytes(changed)
        record = dict(self.record, plan_hash=hashlib.sha256(changed).hexdigest())
        self.assertTrue(validate_checkpoint(record, changed, self.root))
        for active in (["B", "C"], ["D"]):
            running = dict(record, completed=["A"], joint_tasks=[], in_progress=active,
                           evidence=record["evidence"][:1])
            self.assertTrue(validate_checkpoint(running, changed, self.root))

    def test_only_current_joint_success_releases_consumer(self):
        from scripts.validate_plan_dag import frontier

        record = dict(self.record, completed=list("ABC"), evidence=self.record["evidence"][:-1])
        self.assertEqual(validate_checkpoint(record, self.data, self.root), [])
        for edit, expected in [
            ({}, ["D"]), (dict(integration_passes=["B"]), ["B", "C"]),
            (dict(integration_revision="stale"), ["B", "C"]),
            (dict(integration_revision=None), ["B", "C"]),
            (dict(blocked=["B"]), ["C"]), (dict(plan_hash="stale"), ["A"]),
        ]:
            fresh = dict(self.current, **edit)
            pending, reopened, blocked = reconcile(record, fresh)
            done = set(record["completed"]) - set(reopened)
            self.assertEqual(frontier(self.graph, done, (), blocked, 2), expected)
            self.assertIn("D", pending)
        for edit in (dict(integration_passes=[]), dict(passes=["A", "B", "D"]),
                     dict(integration_revision="stale"), dict(joint_tasks=["C"])):
            self.assertEqual(reconcile(self.record, dict(self.current, **edit))[1], list("BCD"))
        self.assertEqual(reconcile(self.record, self.current)[1], [])

    def reviewed(self, **changes):
        """Current evidence for one independent PASS on the delivered build."""
        build = dict(revision="combined", artifact="b" * 64, diff="c" * 64)
        target = dict(scope="whole change", build=build, reviewer="fresh",
                      contributors=["maker", "unit-reviewer"], checks_completed=7)
        review = dict(scope="whole change", build=dict(build), reviewer="fresh", sequence=8,
                      plan_hash=self.record["plan_hash"], integration_revision="combined",
                      review="independent", verdict="PASS", disposition="none", ref="review-1")
        return dict(self.current, review_target=target, review_evidence=dict(review, **changes))

    def assert_not_current(self, record, current, reason):
        trace = review_trace(record, current)
        self.assertEqual((trace["historical_review"], trace["review"]), ("independent", "pending"))
        self.assertIsNone(trace["review_verdict"])
        self.assertIsNone(trace["review_ref"])
        self.assertRegex(trace["review_reason"], reason)
        return trace

    def test_saved_independent_review_is_history_after_a_base_change(self):
        record = dict(self.record, completed=["A"], joint_tasks=[], evidence=self.record["evidence"][:1],
                      review="independent")
        raw = json.dumps(record, sort_keys=True)
        self.assertEqual(validate_checkpoint(record, self.data, self.root), [])
        current = dict(self.current, joint_tasks=[], integration_revision=None, base_revision="f" * 40)
        trace = self.assert_not_current(record, current, "base")
        self.assertEqual(trace["reopened"], ["A"])
        self.assertEqual(json.dumps(record, sort_keys=True), raw)
        for bad in (dict(record, review="approved"), {k: v for k, v in record.items() if k != "review"},
                    dict(record, schema_version=2)):
            self.assertTrue(validate_checkpoint(bad, self.data, self.root))
            with self.assertRaisesRegex(ValueError, "invalid checkpoint"):
                review_trace(bad, current)

    def test_changed_target_invalidates_the_whole_review(self):
        record = dict(self.record, review="independent")
        good = self.reviewed()
        self.assertEqual(review_trace(record, good)["review_verdict"], "PASS")
        for key in ("plan_hash", "base_revision", "decisions", "modified_files",
                    "project_verified", "scope_verified"):
            with self.subTest(key):
                trace = self.assert_not_current(record, dict(good, **{key: "changed"}), "changed")
                self.assertEqual(trace["reopened"], list("ABCD"))
        for key in ("revision", "artifact", "diff"):
            with self.subTest(key):
                moved = copy.deepcopy(good)
                moved["review_target"]["build"][key] = "d" * 64
                trace = self.assert_not_current(record, moved, "another target")
                # The delivered build moved. Task evidence keeps its own revision.
                self.assertEqual(trace["reopened"], [])
        trace = self.assert_not_current(record, dict(good, integration_revision="other"), "reopened")
        self.assertEqual(trace["reopened"], list("BCD"))
        rows = {row["task"]: row["current"] for row in trace["trace"]}
        self.assertEqual(rows, dict(A=True, B=False, C=False, D=False))
        # One failed task cannot leave part of a whole-change verdict standing.
        trace = self.assert_not_current(record, dict(good, passes=list("ABC")), "reopened")
        self.assertEqual(trace["reopened"], ["D"])

    def test_only_fresh_eligible_review_restores_a_verdict(self):
        for saved in ("independent", "pending", "self", "incomplete"):
            trace = review_trace(dict(self.record, review=saved), self.reviewed())
            self.assertEqual([trace[k] for k in ("historical_review", "review", "review_verdict",
                                                 "review_ref", "review_reason")],
                             [saved, "independent", "PASS", "review-1", None])
        record = dict(self.record, review="independent")
        for change, reason in [
            (dict(reviewer=None), "identity"), (dict(reviewer="other"), "identity"),
            (dict(sequence=7), "predates"), (dict(sequence=None), "predates"), (dict(sequence=True), "predates"),
            (dict(scope="part"), "target"), (dict(plan_hash="e" * 64), "target"), (dict(build=None), "target"),
            (dict(integration_revision=None), "target"), (dict(ref=" "), "reference"),
            (dict(review=None), "class"), (dict(verdict=None), "class"), (dict(verdict="pass"), "class"),
            (dict(verdict="SELF_REVIEW_ONLY"), "class"), (dict(review="self"), "self-review"),
            (dict(disposition="open"), "resolved"), (dict(disposition=None), "resolved"),
        ]:
            with self.subTest(change):
                self.assert_not_current(record, self.reviewed(**change), reason)
        for evidence in (None, {}, "independent"):
            with self.subTest(evidence):
                self.assert_not_current(record, dict(self.reviewed(), review_evidence=evidence), ".")
        for change, reason in [
            (dict(contributors=["Fresh"]), "took part"),
            (dict(reviewer="fr\u00e9sh", contributors=["FRE\u0301SH"]), "took part"), (dict(contributors=["maker", "fresh"]), "took part"),
            (dict(contributors=[]), "role history"), (dict(contributors=None), "role history"),
            (dict(contributors="maker"), "role history"), (dict(reviewer=None), "identity"),
            (dict(checks_completed=None), "predates"), (dict(checks_completed=8), "predates"),
            (dict(build={}), "not observed"), (dict(scope=None), "not observed"),
        ]:
            with self.subTest(change):
                current = self.reviewed()
                current["review_target"].update(change)
                if "contributors" in change and "reviewer" in change:
                    current["review_evidence"]["reviewer"] = change["reviewer"]
                self.assert_not_current(record, current, reason)

        # Adverse and self-review results stay visible and are never a pass.
        for verdict in ("CHANGES_REQUIRED", "BLOCKED"):
            trace = review_trace(record, self.reviewed(verdict=verdict, disposition="open"))
            self.assertEqual((trace["review"], trace["review_verdict"]), ("independent", verdict))
            self.assertIn(verdict, trace["review_reason"])
        current = self.reviewed(review="self", verdict="SELF_REVIEW_ONLY", reviewer="maker")
        current["review_target"]["reviewer"] = "maker"
        trace = review_trace(record, current)
        self.assertEqual((trace["review"], trace["review_verdict"]), ("self", "SELF_REVIEW_ONLY"))
        self.assertTrue(trace["review_reason"])

    def handle(self, name):
        """Bind C's resource to a name the coordinator must resolve."""
        data = self.data.replace(b"db:shipping", name.encode())
        (self.root / "plan.md").write_bytes(data)
        graph = json.loads(data.decode().split("```json\n")[1].split("\n```")[0])
        plan_hash = hashlib.sha256(data).hexdigest()
        return data, graph, dict(self.record, plan_hash=plan_hash), dict(self.current, plan_hash=plan_hash)

    def private(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / ".gitignore").write_text("/.panda-suite/\n")

    def test_same_bindings_decide_save_and_resume(self):
        from scripts.validate_plan_dag import frontier, resolve_resources

        self.private()
        for name in ("alias:store", "service:store", "ALIAS:Store"):
            with self.subTest(name):
                data, graph, record, current = self.handle(name)
                good, bad = {name: "db:shipping"}, {name: "database:Billing"}
                self.assertEqual(binding_status(graph, record, good), "ok")
                path = save(record, data, self.root, authorized=True, redacted=True, aliases=good)
                raw, saved = path.read_bytes(), sorted(path.parent.iterdir())
                self.assertNotIn(b"db:shipping", raw)
                loaded = read_json(path)
                fresh = dict(current, graph=resolve_resources(graph, good))
                self.assertEqual(reconcile(loaded, fresh)[1], [])

                # The same record is refused as a new claim after the store moves.
                self.assertEqual(binding_status(graph, record, bad), "conflict")
                with self.assertRaises(ValueError):
                    save(record, data, self.root, authorized=True, redacted=True, aliases=bad)
                self.assertEqual(sorted(path.parent.iterdir()), saved)
                resolved = resolve_resources(graph, bad)
                moved = dict(current, graph=resolved)
                self.assertEqual(reconcile(loaded, moved)[1], list("BCD"))
                self.assertEqual(reconcile(loaded, dict(moved, passes=list("BCD")))[1], list("ABCD"))
                unfinished = dict(loaded, completed=list("ABC"), evidence=[
                    e for e in loaded["evidence"] if e["task"] != "D"])
                pending, reopened, _ = reconcile(unfinished, moved)
                self.assertEqual((pending, reopened), (list("BCD"), ["B", "C"]))
                self.assertEqual(frontier(resolved, {"A"}, (), (), 2), ["B"])
                self.assertEqual(frontier(resolved, {"A"}, {"B"}, (), 2), [])
                self.assertEqual(path.read_bytes(), raw)

    def test_bindings_need_a_v2_plan(self):
        graph = read_json(Path("tests/fixtures/plans/diamond.json"))
        rows = "\n".join(f"- [ ] {t['id']} — {t['title']}\n  {' '.join(t['acceptance'])}" for t in graph["tasks"])
        data = f"{rows}\n## Task graph\n```json\n{json.dumps(graph)}\n```".encode()
        (self.root / "plan.md").write_bytes(data)
        record = read_json(Path("tests/fixtures/checkpoints/partial.json"))
        record.update(plan_hash=hashlib.sha256(data).hexdigest(), snapshot_id="s1", completed=[], evidence=[])
        for aliases in (None, {}):
            self.assertEqual(validate_checkpoint(record, data, self.root, aliases=aliases), [])
        for aliases in ({"service:store": "db:shipping"}, "junk"):
            self.assertEqual(validate_checkpoint(record, data, self.root, aliases=aliases),
                             ["resource bindings need a v2 plan"])

    def test_unresolved_handle_defers_only_shared_claims(self):
        self.private()
        data, graph, record, _ = self.handle("alias:store")
        one = record["evidence"][:1]
        running = dict(record, completed=["A"], joint_tasks=[], in_progress=["B", "C"], evidence=one)
        for claim in (record, running):
            for aliases in (None, {}, {"alias:other": "db:shipping"}, {"alias:store": "alias:later"}):
                with self.subTest(aliases):
                    self.assertEqual(binding_status(graph, claim, aliases), "required")
                    self.assertEqual(validate_checkpoint(claim, data, self.root, aliases=aliases), [BINDINGS_REQUIRED])
            with self.assertRaises(ValueError):
                save(claim, data, self.root, authorized=True, redacted=True)
        for alone in (dict(running, in_progress=["C"]), dict(running, in_progress=["B"]), dict(running, in_progress=[])):
            self.assertEqual(validate_checkpoint(alone, data, self.root), [])
        # A real resource may share the name of a provisional binding.
        for taken in ("unbound:alias:store", " Unbound:Alias:store"):
            graph["tasks"][1]["shared_mutable_state"] = [taken]
            self.assertEqual(binding_status(graph, record), "required")
            self.assertEqual(binding_status(graph, record, {"alias:store": "db:shipping"}), "ok")
        # A literal name needs no binding, and no binding can rescue a real clash.
        data, graph, record, _ = self.handle("service:store")
        self.assertEqual(validate_checkpoint(record, data, self.root), [])
        both = json.loads(json.dumps(graph).replace("service:store", "alias:store").replace("db:billing", "alias:store"))
        self.assertEqual(binding_status(both, record), "conflict")
        for bad in ({"cache:a": "cache:a"}, {"alias:store": ""}, []):
            self.assertTrue(validate_checkpoint(record, data, self.root, aliases=bad))
            with self.assertRaises(ValueError):
                binding_status(graph, record, bad)

    def staged(self, specification=None, quality=None):
        """The same delivery reviewed in two ADLC stages by one eligible reviewer."""
        current = self.reviewed()
        row = current["review_evidence"]
        stages = dict(specification=dict(row, ref="spec-1", **(specification or {})),
                      quality=dict(row, ref="quality-1", **(quality or {})))
        return dict(current, adlc=True, review_evidence=stages)

    def test_adlc_needs_both_stages_on_one_delivery(self):
        record = dict(self.record, review="independent")
        trace = review_trace(record, self.staged())
        self.assertEqual((trace["review"], trace["review_verdict"], trace["review_reason"]),
                         ("independent", "PASS", None))
        self.assertEqual({k: v["ref"] for k, v in trace["review_stages"].items()},
                         dict(specification="spec-1", quality="quality-1"))
        self.assertIsNone(review_trace(record, self.reviewed())["review_stages"])

        for verdict in ("CHANGES_REQUIRED", "BLOCKED"):
            for stage in ("specification", "quality"):
                with self.subTest(verdict, stage=stage):
                    trace = review_trace(record, self.staged(**{stage: dict(verdict=verdict)}))
                    self.assertEqual(trace["review_verdict"], verdict)
                    self.assertIn(stage, trace["review_reason"])
        other = dict(revision="combined", artifact="d" * 64, diff="c" * 64)
        for stage in ("specification", "quality"):
            for change, reason in [(dict(build=other), "target"), (dict(disposition="open"), "resolved"),
                                   (dict(sequence=7), "predates"), (dict(reviewer="maker"), "identity"),
                                   (dict(verdict=None), "class")]:
                with self.subTest(change, stage=stage):
                    trace = self.assert_not_current(record, self.staged(**{stage: change}), stage + ".*" + reason)
                    self.assertEqual(trace["review_stages"][stage]["verdict"], None)
            missing = self.staged()
            del missing["review_evidence"][stage]
            self.assert_not_current(record, missing, stage + ": missing")
        # A combined PASS cannot stand in for the stages, nor an unknown activation.
        for active in (True, None, "yes"):
            self.assert_not_current(record, dict(self.reviewed(), adlc=active), "specification: missing")

        two = self.staged(quality=dict(reviewer="second"))
        two["review_target"]["reviewer"] = dict(specification="fresh", quality="second")
        self.assertEqual(review_trace(record, two)["review_verdict"], "PASS")
        two["review_target"]["contributors"].append("second")
        self.assert_not_current(record, two, "quality: reviewer took part")

        # Self-review stays labeled and never becomes the independent pass.
        mixed = self.staged(quality=dict(review="self", verdict="SELF_REVIEW_ONLY"))
        trace = review_trace(record, mixed)
        self.assertEqual((trace["review"], trace["review_verdict"]), ("self", "SELF_REVIEW_ONLY"))
        self.assertIn("quality", trace["review_reason"])

    def test_rejected_worker_retry_and_moved_binding_reopen_together(self):
        """Follow one batch from delivery through review, interruption and a changed store."""
        from scripts.validate_plan_dag import frontier, resolve_resources

        data, graph, record, current = self.handle("alias:store")
        shipping, billing = {"alias:store": "db:shipping"}, {"alias:store": "db:billing"}
        env = dict(PATH=os.environ["PATH"], HOME=str(self.root), GIT_CONFIG_NOSYSTEM="1", LC_ALL="C")

        def git(tree, *args):
            return subprocess.check_output(["git", *args], cwd=tree, env=env, text=True).strip()

        def sha(text):
            return hashlib.sha256(text.encode()).hexdigest()

        owner = self.root / "owner"
        for task in "abcd":
            (owner / "src" / task).mkdir(parents=True)
            (owner / "src" / task / "file").write_text("old")
        (owner / "plan.md").write_bytes(data)
        (owner / ".gitignore").write_text("/.panda-suite/\n")
        git(owner, "init", "-q", "-b", "main")
        git(owner, "config", "user.name", "Fixture")
        git(owner, "config", "user.email", "fixture@example.invalid")
        git(owner, "add", ".")
        git(owner, "commit", "-qm", "A verified")
        base = git(owner, "rev-parse", "HEAD")
        guard = runpy.run_path("skills/panda-lead/scripts/isolation.py")["Batch"](owner, base)
        grants = {}

        def deliver(unit, worker, *paths):
            tree = self.root / worker
            grant = dict(access="write", owns_paths=["src/" + unit.lower()], read_paths=["src"], excluded_paths=[])
            job = guard.reserve(unit, worker, tree, worker, authorized=True, grant=grant)
            grants[job] = grant
            git(owner, "worktree", "add", "-qb", worker, str(tree), base)
            guard.start(job, authorized=True)
            for path in paths:
                (tree / path).write_text(worker)
            git(tree, "commit", "-qam", worker)
            return job, guard.finish(job, "passed", current_grant=grant)

        self.assertEqual(frontier(resolve_resources(graph, shipping), {"A"}, (), (), 2), ["B", "C"])
        b, tip_b = deliver("B", "b1", "src/b/file")
        with self.assertRaisesRegex(ValueError, "outside grant"):
            deliver("C", "c1", "src/c/file", "src/a/file")
        c1 = guard.records["c1"]["assignment"]
        with self.assertRaises(ValueError):
            guard.check_join([b, c1], current_grants=grants)
        with self.assertRaises(ValueError):
            guard.reserve("C", "c2", self.root / "c2", "c2", authorized=False)
        c, tip_c = deliver("C", "c2", "src/c/file")

        trial = self.root / "trial"
        git(owner, "worktree", "add", "-qb", "trial", str(trial), base)
        for tip in (tip_b, tip_c):
            git(trial, "merge", "-q", "--no-edit", tip)
        revision = git(trial, "rev-parse", "HEAD")
        receipts = dict(checks=dict(revision=revision, result="passed", reference="checks"),
                        review=dict(revision=revision, reviewer="fresh", verdict="PASS", reference="spec-1"))
        delta = guard.check_combined([b, c], revision, grants=grants, receipts=receipts)
        self.assertEqual(sorted(delta), ["src/b/file", "src/c/file"])

        files = [dict(path=p, kind="modified", before=sha("old"), after=sha((trial / p).read_text()))
                 for p in sorted(delta)]
        record.update(completed=list("ABC"), base_revision=base, modified_files=files, review="independent",
                      evidence=[dict(e, revision=revision) for e in record["evidence"] if e["task"] != "D"])
        path = save(record, data, trial, authorized=True, redacted=True, aliases=shipping)
        raw = path.read_bytes()
        loaded = read_json(path)
        build = dict(revision=revision, artifact=sha(git(trial, "ls-tree", "-r", revision)),
                     diff=sha(git(trial, "diff", "--binary", base, revision)))
        self.record = loaded
        fresh = self.staged()
        fresh.update(loaded, graph=resolve_resources(graph, shipping), integration_revision=revision,
                     integration_passes=["B", "C"], passes=list("ABC"))
        fresh["review_target"].update(build=build, contributors=sorted(guard.records))
        for row in fresh["review_evidence"].values():
            row.update(build=build, plan_hash=loaded["plan_hash"], integration_revision=revision)
        trace = review_trace(loaded, fresh)
        self.assertEqual((trace["review_verdict"], trace["reopened"], trace["pending"]), ("PASS", [], ["D"]))

        moved = dict(fresh, graph=resolve_resources(graph, billing))
        trace = self.assert_not_current(loaded, moved, "reopened")
        self.assertEqual((trace["reopened"], trace["pending"]), (["B", "C"], list("BCD")))
        self.assertEqual(frontier(moved["graph"], {"A"}, (), (), 2), ["B"])
        with self.assertRaises(ValueError):
            save(record, data, trial, authorized=True, redacted=True, aliases=billing)
        self.assertEqual(path.read_bytes(), raw)

        # Returning to shipping is not enough once checks ran again. Review must follow them.
        again = copy.deepcopy(fresh)
        again["review_target"]["checks_completed"] = 9
        self.assert_not_current(loaded, again, "specification: review predates")
        for row in again["review_evidence"].values():
            row["sequence"] = 10
        self.assertEqual(review_trace(loaded, again)["review_verdict"], "PASS")
        self.assertEqual(git(owner, "rev-parse", "HEAD"), base)

    def test_live_aliases_are_rechecked_on_resume(self):
        from scripts.validate_plan_dag import frontier, resolve_resources

        for handle in ("service:store", "alias:store"):
            data = self.data.replace(b"db:shipping", handle.encode())
            (self.root / "plan.md").write_bytes(data)
            graph = json.loads(data.decode().split("```json\n")[1].split("\n```")[0])
            record = dict(self.record, plan_hash=hashlib.sha256(data).hexdigest())
            current = dict(self.current, plan_hash=record["plan_hash"])
            for target, conflict in (("db:billing", True), ("db:shipping", False)):
                bindings = {handle: target}
                resolved = resolve_resources(graph, bindings)
                self.assertEqual(frontier(resolved, {"A"}, (), (), 2), ["B"] if conflict else ["B", "C"])
                self.assertEqual(reconcile(record, dict(current, graph=resolved))[1],
                                 list("BCD") if conflict else [])
                errors = validate_checkpoint(record, data, self.root, aliases=bindings)
                self.assertEqual(bool(errors), conflict)
