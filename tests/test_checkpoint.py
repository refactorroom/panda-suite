import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.checkpoint import read_json, reconcile, save, validate_checkpoint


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
        record.update(completed=["T1", "T2", "T3", "T4"], plan_hash="abc")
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
        from scripts.checkpoint import review_trace

        link = dict(
            plan_hash="abc", task="T2", criterion="A2", requirement="R2", location="spec.md"
        )
        trace = review_trace(batch, dict(complete, links=[link, dict(link, plan_hash="old")]))
        self.assertEqual(trace["trace"][1]["links"], [link])

        for value in ("pending", "self", "incomplete"):
            trace = review_trace(dict(record, review=value), current)
            self.assertEqual(trace["review"], value)
            self.assertIsNone(trace["links"])
            self.assertFalse(trace["last_check_complete"])
