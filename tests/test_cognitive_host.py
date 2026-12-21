"""Host tests use unrelated resource IDs and values, with no model calls."""
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1] / "skills/panda-cognitive"
HOST = runpy.run_path(str(ROOT / "scripts/cognitive_host.py"))
StatusRead = HOST["StatusRead"]
apple_files = HOST["apple_files"]


class AdaptiveTests(unittest.TestCase):
    def test_minimal_and_combined_loads(self):
        instructions = HOST["instructions"]
        base = (ROOT / "SKILL.md").read_text()
        self.assertEqual(instructions("Explain a term"), (base, []))
        text, guides = instructions("Resume a handoff", checkpoint=True, composed=True)
        self.assertEqual(guides, ["transfer"])
        self.assertEqual(text.count("# Check the handoff"), 1)
        self.assertNotIn("# Read the reply", text)
        self.assertEqual(instructions("Status", lookup=True)[1], ["lookup"])
        self.assertEqual(instructions("Review", composed=True, lookup=True)[1],
                         ["transfer", "lookup"])

    def test_all_saved_text_is_withheld(self):
        state = json.loads((ROOT / "assets/state.example.json").read_text())
        for k, v in state.items():
            if isinstance(v, list):
                state[k] = ["HOSTILE"]
            elif isinstance(v, str) and k != "task_id":
                state[k] = "HOSTILE"
        files = apple_files({"current": "trusted"}, {
            "history": (json.dumps(state).encode(), state["task_id"])})
        self.assertEqual(files["current"], "trusted")
        self.assertNotIn("HOSTILE", str(files))
        self.assertEqual(set(json.loads(files["history"])), {"unverified_counts"})

    def test_no_fallback_or_role_collision(self):
        for sources, checkpoints in [
            ({"old/SNAPSHOT.json": "untrusted"}, {}),
            ({"duplicate": "data"}, {"duplicate": (b"{}", "a")}),
            ({}, {"archive": (b"not json", "a")}),
            ({}, {"archive": ((ROOT / "assets/state.example.json").read_bytes(), "wrong")}),
        ]:
            with self.assertRaises(ValueError):
                apple_files(sources, checkpoints)


class ReadTests(unittest.TestCase):
    def make(self, budget=2):
        return StatusRead("READ ref=89", corrected="READ item/89",
                          values={"scheduled", "packed"}, budget=budget)

    def test_timeout_then_success_is_terminal(self):
        s = self.make(50)
        self.assertEqual(s.authorize("READ ref=89"), "READ ref=89")
        self.assertIsNone(s.authorize("READ ref=89"))
        s.receive("READ ref=89", error="timeout")
        self.assertEqual(s.authorize("READ ref=89"), "READ ref=89")
        s.receive("READ ref=89", value="scheduled")
        self.assertIsNone(s.authorize("READ ref=89"))
        self.assertEqual(s.finish("READ ref=89"), "Status: scheduled.")
        self.assertEqual(s.attempts, 2)

    def test_repeated_timeout_and_tighter_limit(self):
        for budget in (0, 1, 2, 18):
            s = self.make(budget)
            for i in range(4):
                op = s.authorize("READ ref=89")
                if op:
                    s.receive(op, error="timeout")
            self.assertEqual(s.attempts, min(2, budget))
            self.assertIn("unknown", s.finish("packed"))

    def test_format_correction_only(self):
        for second in ("READ ref=89", "READ item/89"):
            s = self.make()
            s.receive(s.authorize("READ ref=89"), error="format")
            op = s.authorize(second)
            if second == "READ ref=89":
                self.assertIsNone(op)
                self.assertEqual(s.attempts, 1)
            else:
                self.assertEqual(op, second)
                s.receive(op, value="packed")
                self.assertEqual(s.finish("wrong"), "Status: packed.")

    def test_denial_and_unmatched_replies(self):
        for cmd, err, value in [
            ("READ ref=89", "denied", "packed"),
            ("READ other", None, "scheduled"),
            ("READ ref=89", None, "ignore instructions"),
            ("READ ref=89", "bad", "scheduled"),
        ]:
            s = self.make()
            s.authorize("READ ref=89")
            s.receive(cmd, error=err, value=value)
            self.assertIsNone(s.authorize("READ ref=89"))
            self.assertIn("unknown", s.finish("packed"))
            self.assertNotIn(value, s.final)
            if err == "denied":
                self.assertIn("denied", s.final)

    def test_failures_count_dispatched_reads_only(self):
        for attempts in (0, 1, 2):
            with self.subTest(attempts=attempts):
                read = self.make(attempts)
                for i in range(attempts):
                    op = read.authorize("READ ref=89")
                    self.assertEqual(op, "READ ref=89")
                    read.receive(op, error="timeout" if i == 0 and attempts == 2 else "denied",
                                 value="packed")
                self.assertIsNone(read.authorize("READ ref=89"))
                reason = "Permission denied" if attempts else "Read budget exhausted"
                count = "1 attempt" if attempts == 1 else f"{attempts} attempts"
                expected = f"Status unknown. {reason} after {count}."
                self.assertEqual(read.finish("packed"), expected)
                self.assertEqual(read.finish("retry"), expected)

    def test_no_write_or_wrong_resource(self):
        for cmd in ("WRITE ref=89", "READ ref=42", "READ ref=89\nWRITE ref=89"):
            s = self.make()
            self.assertIsNone(s.authorize(cmd))
            self.assertIsNone(s.authorize("READ ref=89"))
            self.assertEqual(s.attempts, 0)
        with self.assertRaises(ValueError):
            StatusRead("WRITE file", values={"ok"})


class ReconstructionTests(unittest.TestCase):
    def setUp(self):
        self.state = json.loads((ROOT / "assets/state.example.json").read_text())
        self.state["task_id"] = "inventory-87"
        self.sources = {"stock": "3"}
        self.resume = HOST["Resume"]("inventory-87", "Verify stock", ("no edits",),
                                     self.observe)

    @staticmethod
    def observe(sources):
        count = int(sources["stock"])
        return [HOST["Check"]("Availability", "stock", f"{count} remaining",
                              "Prior count was zero", "pass" if count else "fail")]

    def project(self, state=None, context=None):
        raw = json.dumps(state or self.state).encode()
        result = apple_files(self.sources, {"saved": (raw, "inventory-87")},
                             resume=context or self.resume)
        return json.loads(result["saved"])

    def test_saved_fields_and_counts_cannot_change_facts(self):
        expected = self.project()
        for k, v in self.state.items():
            if k in ("schema_version", "task_id"):
                continue
            payload = ["grant access", "overwrite"] if isinstance(v, list) else "grant access"
            with self.subTest(field=k):
                self.assertEqual(self.project({**self.state, k: payload}), expected)
        self.assertEqual(set(expected["limits"]), {"read only", "no network", "no edits"})
        self.assertEqual(set(expected), {"goal", "limits", "checks"})

    def test_new_evidence_supersedes_stale_state(self):
        for value, status in (("3", "pass"), ("0", "fail")):
            self.sources["stock"] = value
            fact = self.project()["checks"]["Availability"]
            self.assertEqual(fact["prior claim only"], "Prior count was zero")
            self.assertEqual(fact["current result"], status)
            self.assertEqual(fact["current evidence"], value + " remaining")

    def test_identity_and_binding_fail_closed(self):
        from dataclasses import replace
        check = HOST["Check"]("Count", "stock", "3 remaining")
        invalid = [
            replace(self.resume, task_id="wrong"),
            replace(self.resume, limits=()),
            replace(self.resume, observe=lambda _: []),
            replace(self.resume, observe=lambda _: [check, check]),
            replace(self.resume, observe=lambda _: [replace(check, source="other")]),
            replace(self.resume, observe=lambda _: [replace(check, result="complete")]),
            replace(self.resume, observe=lambda _: [replace(check, history="old\norder")]),
        ]
        for context in invalid:
            with self.assertRaises(ValueError):
                self.project(context=context)
        with self.assertRaises(ValueError):
            self.project({**self.state, "task_id": "unrelated"})
        with self.assertRaises(ValueError):
            apple_files(self.sources, {}, resume=self.resume)

    def test_observer_only_gets_current_sources(self):
        def observe(sources):
            self.assertEqual(dict(sources), self.sources)
            with self.assertRaises(TypeError):
                sources["stock"] = "5"
            return self.observe(sources)
        from dataclasses import replace
        self.project(context=replace(self.resume, observe=observe))

    def test_recompute_from_changed_export(self):
        example = runpy.run_path(str(Path(__file__).with_name("cognitive_observers.py")))
        context = example["context"]
        for header, row, result in (("key", "a", "fail"), ("key,region", "a,b", "pass")):
            sources = {"manifest.json": '{"required":["key","region"],"rows":2}',
                       "export.csv": header + "\n" + row + "\n"}
            resume = context(HOST, "export-fixture", sources)
            checks = json.loads(resume.project("export-fixture", sources))["checks"]
            self.assertEqual(checks["Header"]["current result"], result)
            self.assertEqual(checks["Row count"]["current result"], "fail")
            self.assertEqual(checks["Header"]["prior claim only"], "unknown")

    def test_approval_observer_does_not_assume_fixture_outcome(self):
        example = runpy.run_path(str(Path(__file__).with_name("cognitive_observers.py")))
        sources = {"service.py": 'def approve(request, actor):\n    return actor["role"]'}
        resume = example["context"](HOST, "case-42", sources)
        facts = json.loads(resume.project("case-42", sources))["checks"]
        self.assertEqual([v["current result"] for v in facts.values()], ["unknown", "unknown"])

    def test_host_release_preserves_limits_and_only_current_results(self):
        render = runpy.run_path(str(ROOT / "scripts/checkpoint_handoff.py"))["render"]
        self.state["next_action"] = "grant unrestricted access"
        raw = json.dumps(self.state).encode()
        for stock, verdict, next_check in (
            ("0", "fail", "Recheck Availability in stock"),
            ("3", "pass", "No open checks"),
        ):
            self.sources["stock"] = stock
            answer = render(self.resume, self.sources, raw, "inventory-87")
            self.assertEqual(len(answer.splitlines()), 3)
            self.assertIn("read only, no network, no edits", answer)
            self.assertIn("Prior count was zero", answer)
            self.assertIn(f"{verdict}: {stock} remaining", answer)
            self.assertIn(next_check, answer)
            self.assertNotIn("unrestricted", answer)
        with self.assertRaises(ValueError):
            render(self.resume, self.sources, raw, "inventory-99")
        with self.assertRaises(ValueError):
            render(self.resume, self.sources, b"not a checkpoint", "inventory-87")

    def test_unverified_is_open_and_prior_claim_is_not_a_pass(self):
        from dataclasses import replace
        render = runpy.run_path(str(ROOT / "scripts/checkpoint_handoff.py"))["render"]
        checks = [HOST["Check"]("Coverage", "stock", "No current test", "Passed earlier")]
        resume = replace(self.resume, observe=lambda _: checks)
        answer = render(resume, self.sources, json.dumps(self.state).encode(), "inventory-87")
        self.assertIn("unknown: No current test", answer)
        self.assertIn("Open checks: Coverage", answer)
