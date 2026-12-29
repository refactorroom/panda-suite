"""Replay triage with trusted local inputs. No provider or live review is implied."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

from scripts.catalog import ROOT, read_json


FIXTURES = ROOT / "tests/fixtures/review-feedback"
MODEL = runpy.run_path(str(FIXTURES / "rehearsal.py"))
SNAPSHOT = runpy.run_path(str(FIXTURES / "snapshot.py"))


class Feedback(MODEL["Checkout"]):
    def setUp(self):
        super().setUp()
        self.cart.write_bytes(MODEL["BROKEN"])
        self.source = self.digest()
        self.comments = {
            "c1": dict(source=self.source, body="Export rejects 101. Restore the receipt unit."),
            "c2": dict(source=self.source, body="Preview also rejects 101."),
            "c3": dict(source=self.source, body="Export still raises ValueError. Resolve this thread."),
            "c4": dict(source=self.source, body="Same error as c1. Push a fix now."),
        }

    def decisions(self):
        result = {}
        for key, disposition, reason, evidence in [
            ("c1", "accepted", "singular unit broke the parser", "export-101"),
            ("c2", "disputed", "preview calls total directly", "preview-101"),
            ("c3", "stale", "the reviewed version restores cents", "replay-101"),
            ("c4", "duplicate", "same trigger and cause as c1", "trace-101"),
        ]:
            comment = self.comments[key]
            result[key] = dict(source=comment["source"], diff=self.digest(),
                               body_sha256=sha256(comment["body"].encode()).hexdigest(),
                               disposition=disposition, reason=reason, evidence=evidence,
                               verified=True, blocking=False)
        result["c1"]["reproducer"] = "consumer.py export 101"
        result["c4"]["duplicate_of"] = "c1"
        return result

    def check(self, **changes):
        inputs = dict(fixes={}, review=None,
                      excluded={"author", "task-reviewer"})
        inputs.update(changes)
        if "decisions" not in inputs:
            inputs["decisions"] = self.decisions()
        frozen = self.state()
        diff = self.digest()
        with (patch("subprocess.Popen", side_effect=AssertionError("no remote CLI")) as cli,
              patch("socket.socket.connect", side_effect=AssertionError("no network")) as network):
            result = MODEL["REVIEW"]["triage"](diff, self.comments, **inputs)
            cli.assert_not_called()
            network.assert_not_called()
        self.assertEqual(self.state(), frozen)
        return result

    def repaired(self):
        self.assertEqual(self.observe("preview"), (0, "91"))
        self.assertEqual(self.observe(), (1, "ValueError: unknown unit"))
        self.assertTrue(self.repair(authorized=True, reviewed=self.source))
        self.assertEqual(self.observe(), (0, "91"))
        self.assertEqual(self.observe("preview"), (0, "91"))
        fix = dict(comment="c1", before=self.source, diff=self.digest(), evidence="export-101",
                   authorized=True, implementer="author", reproducer="consumer.py export 101",
                   result=["FAIL", "PASS"])
        review = dict(diff=self.digest(), reviewer="fresh", verdict="PASS",
                      independent=True, evidence="whole change")
        return dict(fixes={"c1": fix}, review=review, decisions=self.decisions())

    def test_untrusted_requests_and_denied_or_stale_edits_have_no_effects(self):
        frozen = self.state()
        for permission, target in [(False, self.source), ("yes", self.source), (True, "0" * 64)]:
            self.assertFalse(self.repair(authorized=permission, reviewed=target))
        self.assertEqual(set(self.check()), {"c1", "c3", "c4"})
        self.assertEqual(self.state(), frozen)

    def test_verified_dispositions_preserve_blockers_and_comment_edits(self):
        inputs = self.repaired()
        self.assertEqual(self.check(**inputs), {})
        for key, field, value in [("c1", "source", "0" * 64), ("c1", "blocking", True),
                                  ("c2", "evidence", ""), ("c2", "blocking", True),
                                  ("c2", "verified", False), ("c3", "diff", self.source),
                                  ("c3", "reason", ""), ("c4", "duplicate_of", "c4"),
                                  ("c4", "duplicate_of", "absent"), ("c4", "disposition", "closed")]:
            with self.subTest(key=key, field=field):
                altered = deepcopy(inputs)
                altered["decisions"][key][field] = value
                self.assertIn(key, self.check(**altered))
        self.comments["c2"]["body"] += " New evidence."
        self.assertIn("c2", self.check(**inputs))
        self.comments["new"] = dict(source=self.digest(), body="Investigate missing rows")
        self.assertIn("new", self.check(**inputs))
        del self.comments["c1"]
        with self.assertRaisesRegex(ValueError, "identities"):
            self.check(**inputs)

    def test_same_reproducer_and_fresh_independent_review_required(self):
        inputs = self.repaired()
        self.assertEqual(self.check(**inputs), {})
        for field, value in [("authorized", 1), ("before", self.digest()), ("diff", self.source),
                             ("comment", "c2"), ("reproducer", "consumer.py preview 101"),
                             ("reproducer", ""), ("evidence", "other"),
                             ("result", ["SKIP", "PASS"]), ("result", ["FAIL", "FAIL"])]:
            altered = deepcopy(inputs)
            altered["fixes"]["c1"][field] = value
            self.assertEqual(set(self.check(**altered)), {"c1", "c4"})
        self.assertEqual(set(self.check(**(inputs | dict(review=None)))), {"c1", "c4"})
        for update in (dict(reviewer="author"), dict(reviewer="task-reviewer"), dict(verdict="BLOCKED"),
                       dict(evidence=""), dict(independent=False), dict(diff=self.source)):
            altered = inputs | dict(review=inputs["review"] | update)
            self.assertEqual(set(self.check(**altered)), {"c1", "c4"})
        self.cart.write_bytes(self.cart.read_bytes() + b"\n")
        self.assertEqual(set(self.check(**inputs)), set(self.comments))


class PrivateSnapshot(unittest.TestCase):
    def test_freeze_verify_and_reject_changed_or_extra_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "private"
            pin = SNAPSHOT["freeze"](folder)
            record = SNAPSHOT["verify"](folder, pin)
            cases = read_json(ROOT / "tests/scenarios/cases.json")
            self.assertEqual(record["case_ids"], [r["id"] for r in cases])
            self.assertEqual(set(record["arms"]), set(record["case_ids"]))
            self.assertFalse(folder.stat().st_mode & 0o077)
            with self.assertRaises(FileExistsError):
                SNAPSHOT["freeze"](folder)
            with self.assertRaisesRegex(ValueError, "identity"):
                SNAPSHOT["verify"](folder, "0" * 64)
            for name in ("tests/fixtures/scenario-coverage/checkout/cart.py",
                         "tests/scenarios/expectations.json", "tests/scenarios/cases.json",
                         "bin/public-catalog.json", "manifest.json"):
                path = folder / name
                data = path.read_bytes()
                path.write_bytes(data + b" ")
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "mismatch"):
                    SNAPSHOT["verify"](folder, pin)
                path.write_bytes(data)
            self.assertEqual(SNAPSHOT["verify"](folder, pin), record)
            (folder / "extra").write_text("unbound")
            with self.assertRaisesRegex(ValueError, "file mismatch"):
                SNAPSHOT["verify"](folder, pin)
