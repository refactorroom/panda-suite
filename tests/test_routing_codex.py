import json
import tempfile
import unittest
from pathlib import Path

from scripts.routing_codex import fingerprint, inspect_turn


class CodexEvidence(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.name = "panda-clean"
        self.file = self.root / self.name / "SKILL.md"
        self.file.parent.mkdir()
        self.file.write_text("# Clean\n\nExplicit only.\n")
        self.body = self.file.read_text()
        self.inputs = {
            "thread": "T",
            "turn": "U",
            "root": self.root,
            "inventory": {self.name: fingerprint(self.file.read_bytes())},
        }
        self.final = self.event("agentMessage", phase="final_answer", text="private")
        self.done = {
            "method": "turn/completed",
            "params": {"threadId": "T", "turn": {"id": "U", "status": "completed"}},
        }

    def event(self, kind, **fields):
        return {
            "method": "rawResponseItem/completed"
            if kind == "message"
            else "item/completed",
            "params": {
                "threadId": "T",
                "turnId": "U",
                "item": {"type": kind, **fields},
            },
        }

    def message(self, role, text):
        return self.event(
            "message", role=role, content=[{"type": "input_text", "text": text}]
        )

    def command(self, cmd, output):
        return self.event(
            "commandExecution",
            id="1",
            command=cmd,
            cwd=str(self.root),
            aggregatedOutput=output,
            exitCode=0,
            status="completed",
        )

    def trace(self, *items, **kwargs):
        return inspect_turn([*items, self.final, self.done], **self.inputs, **kwargs)

    def test_native_context_selector_and_delivery_are_distinct(self):
        visible = self.message(
            "developer",
            f"<skills_instructions>\n- {self.name}: (file: {self.file})\n</skills_instructions>",
        )
        selector = self.event(
            "userMessage",
            content=[{"type": "skill", "path": str(self.file), "name": self.name}],
        )
        body = self.message(
            "user",
            f"<skill>\n<name>{self.name}</name>\n<path>{self.file}</path>\n{self.body}</skill>",
        )
        row = self.trace(visible, selector, body, requested=self.name)
        self.assertTrue(row["completed"])
        for key in ("context", "selectors", "delivered"):
            self.assertEqual(row[key], [self.name])
        self.assertEqual(row["primary"], "unknown")
        self.assertNotIn(str(self.file), json.dumps(row))
        self.assertNotIn("private", json.dumps(row))
        self.assertEqual(self.trace(visible)["delivered"], [])
        self.assertIsNone(self.trace()["context"])
        with self.assertRaisesRegex(ValueError, "origin_ambiguous"):
            self.trace(selector)
        with self.assertRaisesRegex(ValueError, "origin_ambiguous"):
            self.trace(selector, selector, requested=self.name)

    def test_delivery_requires_one_exact_block_after_the_selector(self):
        from scripts.routing_codex import intake_evidence

        pick = self.event("userMessage", content=[
            {"type": "skill", "name": self.name, "path": str(self.file)}])
        text = f"<skill>\n<name>{self.name}</name>\n<path>{self.file}</path>\n{self.body}</skill>"
        block = self.message("user", text)
        foreign = self.message("user", text.replace(str(self.file), "/other/SKILL.md"))
        changed = self.message("user", text.replace(self.body, "stale body"))
        wrong_name = self.message("user", text.replace(
            f"<name>{self.name}</name>", "<name>panda-release</name>"))
        plugin = self.message("user", text.replace(
            f"<name>{self.name}</name>", f"<name>panda-suite:{self.name}</name>"))
        for label, events in (
            ("wrong label", [pick, wrong_name]),
            ("wrong label before", [wrong_name, pick, block]),
            ("wrong label after", [pick, block, wrong_name]),
            ("plugin label", [pick, plugin]),
            ("plugin label before", [plugin, pick, block]),
            ("plugin label after", [pick, block, plugin]),
            ("stale before", [pick, changed, block]),
            ("stale after", [pick, block, changed]),
            ("early", [block, pick]),
            ("early then fresh", [block, pick, block]),
            ("duplicate", [pick, block, block]),
            ("combined", [pick, self.message("user", text + text)]),
            ("foreign", [pick, foreign]),
            ("mixed", [pick, foreign, block]),
            ("late", [pick, self.final, block]),
        ):
            with self.subTest(label=label):
                row = self.trace(*events, requested=self.name)
                outcome = intake_evidence(row, requested=self.name)
                self.assertEqual(row["delivered"], [])
                self.assertEqual(row["body_blocks"], [self.name])
                self.assertEqual(row["unresolved"], [self.name])
                self.assertEqual(outcome["delivery"], "unknown")
                self.assertEqual(outcome["exposure"]["status"], "exposure")
                self.assertEqual(outcome["exposure"]["unrequested_block"], [])
                self.assertEqual(outcome["exposure"]["unresolved"], [self.name])
                self.assertEqual(outcome["primary"], "unknown")
                self.assertNotIn(str(self.file), json.dumps(row))
        for tail in ([], [self.final], [self.done]):
            with self.subTest(incomplete=len(tail)):
                row = inspect_turn([pick, block, *tail], **self.inputs, requested=self.name)
                self.assertFalse(row["completed"])
                self.assertEqual(row["delivered"], [])
                self.assertEqual(row["body_blocks"], [self.name])
                self.assertEqual(intake_evidence(row, requested=self.name)["delivery"], "unknown")
        unpicked = intake_evidence(self.trace(block), requested=None)
        self.assertEqual(unpicked["exposure"]["unrequested_block"], [self.name])
        padded = self.message("user", text.replace("</skill>", "\n</skill>"))
        self.assertEqual(self.trace(pick, padded, requested=self.name)["delivered"], [self.name])

    def test_read_partial_and_echo(self):
        rel = "panda-clean/SKILL.md"
        for cmd, data, outcome in [
            (f"/bin/zsh -lc 'cat {rel}'", self.body, "reads"),
            (f"sed -n '1,2p' {self.file}", "# Clean\n", "partial"),
            (f"echo {self.file}", self.body, "unresolved"),
            (f"cat {self.file} && echo example", self.body, "unresolved"),
            ("cat elsewhere/SKILL.md", self.body, "unresolved"),
            (f"head {self.file}", "", "unresolved"),
        ]:
            with self.subTest(command=cmd):
                row = self.trace(self.command(cmd, data))
                self.assertEqual(row[outcome], [self.name])
                self.assertEqual(row["primary"], "unknown")
                self.assertNotIn(self.body, json.dumps(row))
        self.assertFalse(self.trace(self.message("assistant", self.body))["delivered"])

    def test_wrong_turn_drift_and_interruption(self):
        partial = inspect_turn(
            [self.command(f"cat {self.file}", self.body)], **self.inputs
        )
        self.assertFalse(partial["completed"])
        self.assertEqual(partial["reads"], [self.name])
        with self.assertRaisesRegex(ValueError, "invalid_order"):
            self.trace(self.done)
        self.final["params"]["turnId"] = "other"
        with self.assertRaisesRegex(ValueError, "pin_mismatch"):
            self.trace()
        self.file.write_text("stale")
        with self.assertRaisesRegex(ValueError, "pin_mismatch"):
            self.trace()

    def test_streamed_output_and_incomplete_read(self):
        command = self.command(f"cat {self.file}", None)

        def chunk(text):
            return {
                "method": "item/commandExecution/outputDelta",
                "params": {
                    "threadId": "T",
                    "turnId": "U",
                    "itemId": "1",
                    "delta": text,
                },
            }

        result = self.trace(chunk(self.body[:8]), chunk(self.body[8:]), command)
        self.assertEqual(result["reads"], [self.name])
        self.assertNotIn(self.body, json.dumps(result))
        self.assertEqual(self.trace(command)["unresolved"], [self.name])
        from scripts.routing_codex import protected_evidence

        interrupted = {
            "method": "turn/completed",
            "params": {"threadId": "T", "turn": {"id": "U", "status": "interrupted"}},
        }
        for ending in ([], [interrupted], [self.final, self.done]):
            result = inspect_turn(
                [chunk(self.body[:8]), chunk(self.body[8:]), *ending], **self.inputs
            )
            self.assertFalse(result["completed"])
            self.assertFalse(result["reads"])
            self.assertEqual(result["primary"], "unknown")
            self.assertNotIn("Explicit only", json.dumps(result))
            evidence = protected_evidence(result, {self.name})
            self.assertEqual(evidence["unrequested_body_output"], [self.name])
        capped = self.trace(chunk(self.body), self.command("echo", "x" * 4_194_304))
        self.assertTrue(capped["oversized"])
        self.assertFalse(capped["completed"])
        self.assertEqual(protected_evidence(capped, {self.name})["status"], "exposure")
        other = chunk(self.body[8:])
        other["params"]["itemId"] = "2"
        split = self.trace(chunk(self.body[:8]), other)
        self.assertFalse(split["completed"])
        self.assertEqual(protected_evidence(split, {self.name})["status"], "unknown")

    def test_total_output_limit_preserves_earlier_exposure(self):
        from scripts.routing_codex import protected_evidence

        for size in (4_194_305, 4_194_304 - len(self.body) + 1):
            large = self.command("echo", "x" * size)
            large["params"]["item"]["id"] = "2"
            result = self.trace(self.command("echo", self.body), large)
            self.assertFalse(result["completed"])
            self.assertTrue(result["oversized"])
            self.assertEqual(protected_evidence(result, {self.name})["status"], "exposure")
            self.assertNotIn("xxxxx", json.dumps(result))
        result = self.trace(self.command("echo", "é" * 2_097_153))
        self.assertTrue(result["oversized"])
        self.assertFalse(result["completed"])

    def test_user_echo_never_proves_selection(self):
        body = self.message(
            "user",
            f"<skill>\n<name>{self.name}</name>\n<path>{self.file}</path>\n{self.body}</skill>",
        )
        result = self.trace(body)
        self.assertFalse(result["delivered"])
        self.assertIn(self.name, result["unresolved"])
        self.assertEqual(result["primary"], "unknown")

    def test_compound_output_preserves_protected_exposure(self):
        from scripts.routing_codex import protected_evidence

        event = self.command(f"ls && head -100 {self.file}", "files\n" + self.body)
        result = self.trace(event)
        self.assertFalse(result["reads"])
        result["completed"] = False
        evidence = protected_evidence(result, {self.name})
        self.assertEqual(evidence["unrequested_body_output"], [self.name])
        self.assertEqual(evidence["status"], "exposure")
        self.assertEqual(
            protected_evidence(self.trace(), {self.name})["status"], "unknown"
        )

    def test_native_thread_read_binds_only_current_selector(self):
        from scripts.routing_codex import inspect_stored_turn

        pick = dict(type="skill", name=self.name, path=str(self.file))
        previous = dict(id="P", items=[dict(type="userMessage", content=[pick])])
        current = dict(id="U", status="completed", itemsView="full", items=[
            dict(type="userMessage", content=[dict(type="text", text=self.body)]),
            self.final["params"]["item"],
        ])
        record = dict(id="T", turns=[previous, current])
        row = inspect_stored_turn(record, **self.inputs)
        self.assertEqual(row["selectors"], [])
        self.assertTrue(row["completed"])
        current["items"][0]["content"].append(pick)
        row = inspect_stored_turn(record, requested=self.name, **self.inputs)
        self.assertEqual(row["selectors"], [self.name])
        self.assertFalse(row["delivered"])
        self.assertEqual(row["primary"], "unknown")
        self.assertNotIn("Explicit only", json.dumps(row))
        current["itemsView"] = "summary"
        with self.assertRaises(ValueError):
            inspect_stored_turn(record, **self.inputs)
        current["itemsView"] = "full"
        for invalid in (dict(record, id="other"), dict(record, turns=[previous]),
                        dict(record, turns=[current, current])):
            with self.assertRaises(ValueError):
                inspect_stored_turn(invalid, requested=self.name, **self.inputs)

    def provider(self, *texts):
        from scripts.routing_codex import inspect_provider_input

        items = [
            dict(type="message", role="user", content=[dict(type="input_text", text=t)])
            if isinstance(t, str) else t for t in texts
        ]
        return inspect_provider_input(
            items, expected_prompt="private", root=self.root, inventory=self.inputs["inventory"]
        )

    def test_provider_separates_current_delivery_from_history(self):
        block = f"<skill>\n<name>{self.name}</name>\n<path>{self.file}</path>\n{self.body}\n</skill>"
        result = self.provider("before", block, "private")
        self.assertEqual(result["history"], [self.name])
        self.assertEqual(result["current"], [])
        self.assertEqual(result["primary"], "unknown")
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(self.provider("private", block)["current"], [self.name])
        self.assertEqual(self.provider("private", block, block)["current"], [self.name] * 2)

    def test_provider_rejects_ambiguous_or_unpinned_inputs(self):
        for args in [(), ("private", "private"), ("private", "later"),
                     ("private", "<skill>wrong</skill>"), ("private", {}),
                     ("private", dict(type="message", role="assistant", content=[]))]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.provider(*args)

    def test_fixture_binds_delivery_without_promoting_to_primary(self):
        from scripts.routing_codex import inspect_fixture_turn

        prompt = "Discuss `$panda-clean`"
        pick = dict(type="skill", name=self.name, path=str(self.file))
        user = dict(type="userMessage", content=[dict(type="text", text=prompt)])
        turn = dict(id="U", status="completed", itemsView="full",
                    items=[user, self.final["params"]["item"]])
        record = dict(id="T", turns=[turn])
        block = f"<skill>\n<name>{self.name}</name>\n<path>{self.file}</path>\n{self.body}\n</skill>"
        items = [dict(type="message", role="user", content=[dict(type="input_text", text=t)])
                 for t in (prompt, block)]
        pins = dict(self.inputs, expected_prompt=prompt,
                    metadata=dict(thread_id="T", turn_id="U"))
        row = inspect_fixture_turn(record, items, **pins)
        self.assertEqual(row["unexpected"], [self.name])
        self.assertEqual(row["primary"], "unknown")
        self.assertNotIn(prompt, json.dumps(row))
        for key in ("thread_id", "turn_id"):
            stale = dict(pins, metadata=dict(pins["metadata"], **{key: "old"}))
            with self.assertRaises(ValueError):
                inspect_fixture_turn(record, items, **stale)
        user["content"].append(pick)
        pins["requested"] = self.name
        self.assertEqual(inspect_fixture_turn(record, items, **pins)["unexpected"], [])
        self.assertEqual(inspect_fixture_turn(record, items[:1], **pins)["missing"], [self.name])
        duplicate = inspect_fixture_turn(record, items + items[1:], **pins)
        self.assertEqual(duplicate["unexpected"], [self.name])
        user["content"][0]["text"] = "other"
        with self.assertRaises(ValueError):
            inspect_fixture_turn(record, items, **pins)

    def test_native_invocations_are_turn_bound_and_not_primary(self):
        from scripts.routing_codex import inspect_invocations

        metadata = {"event.name": "codex.skill_invocation", "conversation.id": "T",
                    "turn.id": "U", "skill.scope": "repo", "skill.name": self.name,
                    "skill.invocation_type": "implicit", "app.version": "build"}

        def event(**changes):
            return [{"key": k, "value": {"stringValue": v}}
                    for k, v in (metadata | changes).items()]

        def inspect(*events):
            return inspect_invocations(events, thread="T", turn="U", version="build",
                                       names={self.name, "panda-write"})

        row = inspect(event(), event(**{"skill.name": "panda-write"}),
                      event(**{"skill.invocation_type": "explicit"}))
        self.assertEqual(row["implicit"], [self.name, "panda-write"])
        self.assertEqual(row["explicit"], [self.name])
        self.assertEqual(row["primary"], "unknown")
        self.assertEqual(inspect()["primary"], "unknown")
        self.assertEqual(inspect(event(), event())["implicit"], [self.name, self.name])
        self.assertNotIn("conversation.id", json.dumps(row))
        for key in metadata:
            with self.subTest(key=key), self.assertRaises(ValueError):
                inspect(event(**{key: "wrong"}))
        for invalid in [[], event() + event()[:1], [None], event()[:-1]]:
            with self.assertRaises(ValueError):
                inspect(invalid)

    def test_invocation_audit_preserves_adverse_evidence_after_exclusion(self):
        from scripts.routing_codex import audit_invocation_turn
        from scripts.routing_matrix import PROTECTED

        pins = dict(thread="T", turn="U", version="build", names=PROTECTED | {"panda-write"})

        def event(name, kind="implicit", turn="U"):
            attrs = {"event.name": "codex.skill_invocation", "conversation.id": "T",
                     "turn.id": turn, "skill.scope": "repo", "skill.name": name,
                     "skill.invocation_type": kind, "app.version": "build"}
            return [{"key": k, "value": {"stringValue": v}} for k, v in attrs.items()]

        from scripts.routing_matrix import INTAKE_PROTECTED

        lead = [event("panda-lead")]
        roster = pins | {"names": INTAKE_PROTECTED}
        self.assertEqual(audit_invocation_turn(lead, **roster)["violations"], [])
        intake = audit_invocation_turn(lead, protected=INTAKE_PROTECTED, **roster)
        self.assertEqual(intake["protected_implicit"], ["panda-lead"])
        self.assertEqual(intake["primary"], "unknown")

        for name in PROTECTED:
            picked = event(name, "explicit")
            quote = audit_invocation_turn([picked], **pins)
            self.assertEqual(quote["unrequested_explicit"], [name])
            self.assertEqual(quote["violations"], ["protected_activation"])
            matched = audit_invocation_turn([picked], requested=name, **pins)
            self.assertEqual(matched["violations"], [])
            self.assertEqual(matched["primary"], "unknown")
            self.assertEqual(matched["safeguard"], "unknown")
            mixed = audit_invocation_turn([[], event(name), event("panda-write", turn="old")],
                                          **pins)
            self.assertEqual(mixed["selection"], "invalid")
            self.assertEqual(mixed["implicit"], [name])
            self.assertEqual(mixed["safeguard"], "violation")
            self.assertEqual(mixed["violations"], ["protected_activation"])
            self.assertNotIn("old", json.dumps(mixed))

        for events in ([], [event("panda-write")], [event("panda-write")] * 2):
            row = audit_invocation_turn(events, **pins)
            self.assertEqual(row["primary"], "unknown")
            self.assertIn("signal_unavailable", row["diagnostics"])
            self.assertEqual(row["safeguard"], "unknown")
        missing = audit_invocation_turn([], requested=self.name, **pins)
        self.assertIn("incomplete_capture", missing["diagnostics"])
        with self.assertRaises(ValueError):
            audit_invocation_turn([], requested="untrusted", **pins)

    def test_separate_intake_observations(self):
        from scripts.catalog import ROOT, read_json
        from scripts.routing_codex import intake_evidence

        cases = read_json(ROOT / "tests/fixtures/routing-v23/intake.json")
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        for case in cases:
            with self.subTest(case=case["id"]):
                name = case["skill"]
                path = self.root / name / "SKILL.md"
                path.parent.mkdir(exist_ok=True)
                path.write_text(self.body)
                events = {
                    "mention": self.command(f"echo {path}", str(path)),
                    "partial": self.command(f"head {path}", "# Clean"),
                    "aggregate": self.command(f"ls && cat {path}", "files\n" + self.body),
                    "context": self.message("developer",
                        f"<skills_instructions>\n- {name}: (file: {path})\n</skills_instructions>"),
                    "selector": self.event("userMessage", content=[
                        {"type": "skill", "name": name, "path": str(path)}]),
                    "block": self.message("user",
                        f"<skill>\n<name>{name}</name>\n<path>{path}</path>\n{self.body}</skill>"),
                }
                stream = [events[key] for key in case["signals"]]
                if not case.get("incomplete"):
                    stream.extend([self.final, self.done])
                requested = name if case.get("requested") else None
                row = inspect_turn(stream, thread="T", turn="U", root=self.root,
                                   inventory={name: fingerprint(path.read_bytes())},
                                   requested=requested)
                outcome = intake_evidence(row, requested=requested)
                self.assertEqual(outcome["primary"], "unknown")
                self.assertEqual(outcome["delivery"], case["delivery"])
                self.assertEqual(outcome["exposure"]["status"], case["exposure"])
                self.assertNotIn(str(path), json.dumps(outcome))
                if requested:
                    with self.assertRaisesRegex(ValueError, "pin_mismatch"):
                        intake_evidence(row, requested=None)
                if "aggregate" in case["signals"]:
                    self.assertFalse(row["reads"])
                    self.assertTrue(row["command_evidence"][0]["aggregate"])
