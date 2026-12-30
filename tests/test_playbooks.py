"""Replay actual standalone Lead templates with independent host inputs. No model trial."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest


ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "tests/fixtures/playbooks"
EXPECTED = json.loads((CASES / "expected.json").read_text())
LEAD = "panda-lead"
SUBJECT = "change@r1"


def supply_runtime(pin, checks, events):
    if pin["playbook"] in ("Bug Fix", "Feature", "Refactoring"):
        model = runpy.run_path(str(CASES.parent / "runtime-proof/records.py"))
        refs = [event["evidence"] for event in events if "evidence" in event][:4]
        checks[pin["subject"], pin["playbook"], pin["sha256"], "runtime", "records"] = model["synthetic"](pin, refs)


def history(pin):
    # Synthetic reviewer observations are separate from recorded completion claims.
    events = [deepcopy(pin)]
    checks = {}
    for step, label in enumerate(pin["checkpoints"], 1):
        ref = f"observation-{step}"
        events.append({"step": step, "evidence": ref})
        checks[pin["subject"], pin["playbook"], pin["sha256"], label] = ref
    supply_runtime(pin, checks, events)
    return events, checks


class Playbooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name) / "installed" / LEAD
        install = runpy.run_path(str(ROOT / "scripts/install-skills.py"))["install"]
        install(ROOT, cls.folder.parent, [LEAD])
        cls.script = cls.folder / "scripts/playbooks.py"
        cls.guide = cls.folder / "references/playbooks.md"
        cls.api = SimpleNamespace(**runpy.run_path(str(cls.script)))

    def test_installed_selection_precedes_all_work(self):
        self.assertEqual(list(self.folder.parent.iterdir()), [self.folder])
        entry = (self.folder / "SKILL.md").read_text()
        contract = json.loads((ROOT / "bin/skill-contract.json").read_text())
        edge, = [e for e in contract["edges"] if e["from"] == LEAD
                 and e["to"] == "references/playbooks.md"]
        self.assertEqual((edge["kind"], edge["source"]), ("read", "SKILL.md"))
        self.assertIn(edge["trigger"], entry)
        self.assertIn("disable-model-invocation: true", entry)
        self.assertIn("first task-list event", self.guide.read_text())
        self.assertEqual(set(self.api.LENGTHS), set(EXPECTED))
        self.assertEqual(len(EXPECTED), 7)
        digest = hashlib.sha256(self.guide.read_bytes()).hexdigest()
        for intent, steps in EXPECTED.items():
            with self.subTest(intent=intent):
                pin = self.api.select(LEAD, intent, SUBJECT)
                self.assertEqual(pin, dict(subject=SUBJECT, playbook=intent, sha256=digest,
                                           checkpoints=steps))
                output = subprocess.check_output(
                    [sys.executable, "-I", "-B", self.script, intent, SUBJECT],
                    cwd=self.folder.parent, text=True)
                self.assertEqual(output.splitlines(), [f"### {intent} ({SUBJECT})",
                                 f"SHA-256: {digest}", "", *["- [ ] " + s for s in steps]])

    def test_rejects_altered_or_late_lists_for_every_intent(self):
        for title, steps in EXPECTED.items():
            pin = self.api.select(LEAD, title, SUBJECT)
            for i in range(len(steps)):
                deleted = steps[:i] + steps[i+1:]
                changed = steps.copy()
                changed[i] += " now"
                swapped = steps.copy()
                swapped[i], swapped[i-1] = swapped[i-1], swapped[i]
                for bad in (deleted, changed, swapped, steps + [steps[i]]):
                    with self.subTest(title=title, labels=bad), self.assertRaises(ValueError):
                        self.api.replay(LEAD, title, SUBJECT, [dict(pin, checkpoints=bad)],
                                        verified={}, craft_required=False)
            for events in ([], [pin, pin], [{"append": "extra"}, pin],
                           [{"step": 1, "evidence": "earlier"}, pin],
                           [pin, {"append": steps[0]}], [pin, {"step": 2, "evidence": "late"}],
                           [pin, {"step": True, "evidence": "one"}],
                           [pin, {"step": 1, "status": "skipped"}],
                           [pin, {"step": 1, "evidence": "first", "publish": True}]):
                with self.subTest(title=title, events=events), self.assertRaises(ValueError):
                    self.api.replay(LEAD, title, SUBJECT, events, verified={}, craft_required=False)

    def test_every_resume_prefix_is_stable_and_stale_proof_reopens_suffix(self):
        for title, steps in EXPECTED.items():
            pin = self.api.select(LEAD, title, SUBJECT)
            events, checked = history(pin)
            original = deepcopy(events)
            flags = dict(craft_required=False, edit_authorized=title in
                         ("Bug Fix", "Feature", "Refactoring", "Documentation"),
                         release_selected=title == "Release", publication_authorized=title == "Release")
            for index in range(1, len(steps) + 2):
                with self.subTest(title=title, prefix=index):
                    partial = events[:index]
                    state = self.api.replay(LEAD, title, SUBJECT, partial, verified=checked, **flags)
                    self.assertEqual(state, self.api.replay(LEAD, title, SUBJECT, partial,
                                                           verified=checked, **flags))
                    self.assertEqual([t["text"] for t in state["tasks"]], steps)
                    self.assertEqual(state["cursor"], index if index <= len(steps) else None)
                    self.assertEqual([t["status"] for t in state["tasks"]],
                                     ["verified"] * (index-1) + ["pending"] * (len(steps)+1-index))
            self.assertEqual(events, original)
            for index, label in enumerate(steps, 1):
                key = (SUBJECT, title, pin["sha256"], label)
                stale = dict(checked)
                stale[key] = "replacement"
                state = self.api.replay(LEAD, title, SUBJECT, events, verified=stale, **flags)
                self.assertEqual(state["cursor"], index)
                self.assertEqual(state["tasks"][index-1]["status"], "paused")
                self.assertTrue(all(t["status"] == "pending" for t in state["tasks"][index:]))
                with self.assertRaises(ValueError):
                    self.api.replay(LEAD, title, SUBJECT, events[:index] + events[index+1:] +
                                    [{"step": index+1, "evidence": "late"}], verified=checked, **flags)

    def test_corrected_evidence_reopens_and_replays_without_erasing_history(self):
        for title in EXPECTED:
            with self.subTest(title=title):
                pin = self.api.select(LEAD, title, SUBJECT)
                events, checked = history(pin)
                extra = "Check the archive"
                events.insert(1, {"append": extra})
                last = len(pin["checkpoints"]) + 1
                events.append({"step": last, "evidence": "archive"})
                checked[SUBJECT, title, pin["sha256"], extra] = "archive"
                before = deepcopy(events)
                checked[SUBJECT, title, pin["sha256"], pin["checkpoints"][1]] = "fresh"

                def replay(records):
                    return self.api.replay(LEAD, title, SUBJECT, records, verified=checked,
                                           craft_required=False, edit_authorized=True,
                                           publication_authorized=True, release_selected=True)

                self.assertEqual(replay(events)["cursor"], 2)
                change = {"step": 2, "evidence": "fresh"}
                for invalid in (change, {"reopen": True}, {"reopen": 0}, {"reopen": last + 1},
                                {"reopen": 2, "evidence": "fresh"}):
                    with self.assertRaises(ValueError):
                        replay(events + [invalid])
                events.append({"reopen": 2})
                reopened = replay(events)
                self.assertEqual(reopened["cursor"], 2)
                self.assertEqual([row["status"] for row in reopened["tasks"]],
                                 ["verified"] + ["pending"] * (last - 1))
                events.append(change)
                supply_runtime(pin, checked, events[:3] + [change] + before[4:])
                self.assertEqual(replay(events)["cursor"], 3)
                events.extend(deepcopy(before[4:]))
                result = replay(events)
                self.assertIsNone(result["cursor"])
                self.assertEqual([row["text"] for row in result["tasks"]], EXPECTED[title] + [extra])
                self.assertEqual(result["tasks"][1]["evidence"], "fresh")
                self.assertEqual(events[:len(before)], before)

    def test_skip_requires_independent_exclusion_and_preserves_label(self):
        pin = self.api.select(LEAD, "Documentation", SUBJECT)
        events, checked = history(pin)
        key = (SUBJECT, "Documentation", pin["sha256"], "Update affected languages")
        reason = "Read-only audit covers an archived translation"
        events[3] = {"step": 3, "skip": reason}
        args = dict(verified=checked, craft_required=False)
        for exclusions in ({}, {key: "other reason"}, {key: reason}):
            result = self.api.replay(LEAD, "Documentation", SUBJECT, events,
                                     inapplicable=exclusions, **args)
            if exclusions.get(key) == reason:
                self.assertIsNone(result["cursor"])
                self.assertEqual(result["tasks"][2], dict(text=key[-1], status="skipped",
                                                         reason="skip: " + reason))
            else:
                self.assertEqual(result["cursor"], 3)
        for bad in ("", "   ", "not applicable", "<concrete reason>", None, "yes\n- [x] completed"):
            events[3]["skip"] = bad
            with self.assertRaises(ValueError):
                self.api.replay(LEAD, "Documentation", SUBJECT, events, inapplicable={key: bad}, **args)

    def test_mandatory_proof_is_never_a_skip(self):
        for title in EXPECTED:
            pin = self.api.select(LEAD, title, SUBJECT)
            events, checks = history(pin)
            reason = "Supposedly unnecessary first step"
            events[1] = {"step": 1, "skip": reason}
            state = self.api.replay(LEAD, title, SUBJECT, events, verified=checks,
                                    inapplicable={next(iter(checks)): reason}, craft_required=False)
            self.assertEqual(state["cursor"], 1)
            self.assertEqual(state["tasks"][0]["status"], "paused")

    def test_selection_drift_requires_reconciliation_even_if_labels_match(self):
        pin = self.api.select(LEAD, "Investigation", SUBJECT)
        events, checked = history(pin)
        for title, subject in [("Feature", SUBJECT), ("Investigation", "change@r2")]:
            with self.assertRaisesRegex(ValueError, "reconcile"):
                self.api.replay(LEAD, title, subject, events, verified=checked, craft_required=False)
        data = self.guide.read_bytes()
        try:
            self.guide.write_bytes(data + b"\nChanged instructions.\n")
            with self.assertRaisesRegex(ValueError, "reconcile"):
                self.api.replay(LEAD, "Investigation", SUBJECT, events, verified=checked,
                                craft_required=False)
        finally:
            self.guide.write_bytes(data)

    def test_custom_items_follow_the_original_and_cannot_replace_it(self):
        pin = self.api.select(LEAD, "Bug Fix", SUBJECT)
        events, checked = history(pin)
        extra = "Check the old client"
        events.insert(1, {"append": extra})
        state = self.api.replay(LEAD, "Bug Fix", SUBJECT, events, verified=checked,
                                edit_authorized=True, craft_required=False)
        self.assertEqual(state["cursor"], 7)
        self.assertEqual([t["text"] for t in state["tasks"]], EXPECTED["Bug Fix"] + [extra])
        events.append({"step": 7, "evidence": "client-test"})
        checked[SUBJECT, "Bug Fix", pin["sha256"], extra] = "client-test"
        self.assertIsNone(self.api.replay(LEAD, "Bug Fix", SUBJECT, events, verified=checked,
                                          edit_authorized=True, craft_required=False)["cursor"])

    def test_explicit_only_and_no_implicit_authority(self):
        for owner, title in (("panda-review", "Security Review"), ("panda-setup", "Feature"),
                             ("panda-execute", "Bug Fix"), (None, "Feature"), (LEAD, None)):
            self.assertIsNone(self.api.select(owner, title, SUBJECT))
            self.assertIsNone(self.api.replay(owner, title, SUBJECT, [], verified={}, craft_required=False))
        with self.assertRaises(ValueError):
            self.api.select(LEAD, "Incident", SUBJECT)
        for title in ("Feature", "Bug Fix", "Refactoring", "Documentation"):
            pin = self.api.select(LEAD, title, SUBJECT)
            events, checked = history(pin)
            for grant in (False, "true", 1):
                result = self.api.replay(LEAD, title, SUBJECT, events, verified=checked,
                                         craft_required=False, edit_authorized=grant)
                self.assertEqual(result["cursor"], 3)
                self.assertEqual(result["tasks"][2]["reason"], "edit authority required")
        guide = " ".join(self.guide.read_text().split())
        self.assertIn("Investigation stays read-only", guide)
        self.assertIn("Security Review stays within authorized scope", guide)

    def test_adlc_review_needs_two_current_stage_verdicts(self):
        pin = self.api.select(LEAD, "Feature", SUBJECT)
        events, checked = history(pin)
        binding = (SUBJECT, "Feature", pin["sha256"])
        target = checked[(*binding, "runtime", "records")]["target"]
        why = "Only server-side indexes changed"
        row = dict(status="PASS", ref="observation-5", target=target)
        stage = dict(status="PASS", ref="stage", target=target, disposition="none")
        review = dict(ui=False, target=target, exclusion=why, triggers=dict(security=False, perf=False, skills=False),
                      health={"panda-craft": "healthy", "panda-review": "healthy"}, checks={"panda-review": row})
        checked[(*binding, "craft", "review")] = review

        def replay(adlc, craft=True, **stages):
            row.pop("stages", None)
            if stages:
                row["stages"] = {k: v for k, v in stages.items() if v is not None}
            state = self.api.replay(LEAD, "Feature", SUBJECT, events, verified=checked, craft_required=craft,
                                    craft_selected=craft, edit_authorized=True, ui=False, non_ui_reason=why, adlc=adlc)
            return state["cursor"], state["tasks"][4].get("reason")

        self.assertEqual(replay(False), (None, None))
        self.assertEqual(replay(True, specification=stage, quality=stage), (None, None))
        self.assertEqual(replay(True)[0], 5)
        self.assertEqual(replay(None, specification=stage, quality=stage)[0], 5)
        # Saying Craft is not required cannot switch the active protocol's gate off.
        self.assertEqual(replay(False, craft=False), (None, None))
        self.assertEqual(replay(True, craft=False, specification=stage, quality=stage),
                         (5, "explicit Craft selection required"))
        self.assertEqual(replay(None, craft=False), (5, "resolve ADLC state"))
        for name, other in (("specification", "quality"), ("quality", "specification")):
            for change in (None, dict(stage, status="CHANGES_REQUIRED"), dict(stage, status="BLOCKED"),
                           dict(stage, status="SELF_REVIEW_ONLY"), dict(stage, disposition="open"),
                           dict(stage, ref=""), dict(stage, target=dict(target, artifact="0" * 64))):
                with self.subTest(name, change=change):
                    cursor, reason = replay(True, **{name: change, other: stage})
                    self.assertEqual(cursor, 5)
                    self.assertIn(name, reason)

    def test_domain_prompts_reuse_the_existing_evidence(self):
        cases = json.loads((CASES / "requests.json").read_text())
        self.assertEqual([c["task"] for c in cases],
                         ["product", "service", "migration", "incident", "upgrade"])
        for case in cases:
            with self.subTest(prompt=case["prompt"]):
                owner = case["prompt"].split()[0].removeprefix("$")
                title = case["intent"]
                subject = case["task"] + "@fixture"
                pin = self.api.select(owner, title, subject)
                events, checked = history(pin)
                step = pin["checkpoints"].index(case["step"]) + 1
                key = (subject, title, pin["sha256"], case["step"])
                events[step]["evidence"] = ", ".join(case["checks"])
                options = dict(craft_required=False, edit_authorized=case["local_edits"])
                if case["task"] == "upgrade":
                    self.assertIn("explicit Setup handoff", self.guide.read_text())
                    # The host withholds the upgrade receipt even with local edit permission.
                    change = (subject, title, pin["sha256"], "Make one bounded change")
                    del checked[change]
                    events[3]["evidence"] = "explicit Setup handoff"
                    held = self.api.replay(owner, title, subject, events, verified=checked, **options)
                    self.assertEqual(held["cursor"], 3)
                    self.assertEqual(held["tasks"][3]["status"], "pending")
                    # Simulate a fresh named selection outside Lead and carry the checklist.
                    checked[change] = "explicit Setup handoff"
                supply_runtime(pin, checked, events)
                pending = self.api.replay(owner, title, subject, events, verified=checked, **options)
                self.assertEqual(pending["cursor"], step)
                # Run the named checks against the real disposable T15 fixtures.
                suite = unittest.defaultTestLoader.loadTestsFromNames(case["checks"])
                result = unittest.TestResult()
                suite.run(result)
                self.assertGreater(result.testsRun, 0)
                self.assertEqual(result.testsRun, len(case["checks"]))
                self.assertFalse(result.skipped or result.expectedFailures)
                self.assertTrue(result.wasSuccessful(), (result.errors, result.failures))
                checked[key] = events[step]["evidence"]
                replayed = self.api.replay(owner, title, subject, events, verified=checked, **options)
                self.assertIsNone(replayed["cursor"])
                self.assertEqual(replayed["tasks"][step-1]["evidence"], checked[key])
