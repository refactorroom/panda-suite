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
                f"- [ ] {r['id']} — {r['title']} {r['acceptance'][0]}\n" for r in graph["tasks"]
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
