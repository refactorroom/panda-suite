import copy
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.checkpoint import (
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
            (dict(contributors=["Fresh"]), "took part"), (dict(contributors=["maker", "fresh"]), "took part"),
            (dict(contributors=[]), "role history"), (dict(contributors=None), "role history"),
            (dict(contributors="maker"), "role history"), (dict(reviewer=None), "identity"),
            (dict(checks_completed=None), "predates"), (dict(checks_completed=8), "predates"),
            (dict(build={}), "not observed"), (dict(scope=None), "not observed"),
        ]:
            with self.subTest(change):
                current = self.reviewed()
                current["review_target"].update(change)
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
