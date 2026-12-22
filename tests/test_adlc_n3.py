"""N3 reviewer fixtures for one interrupted sequential plan and one obstacle."""
from dataclasses import replace
import unittest

from reviewer.adlc.verification.recovery import Checkpoint, Observation, Recovery, decide


# Separate, synthetic observations. Neither tuple is constructed from the other.
EMITTED = Checkpoint("exports", "tree", "s1", "p1", "r1", ("S1",), "write-2",
                     "inventory", (), 2)
CURRENT = Observation("exports", "tree", "s1", "p1", "r1", "r1",
                      ("S1", "S2", "S3"), ("S1",), ("exports", "s1"),
                      ("exports", "s1", "p1", "S2"), "write-2", "absent",
                      "inventory", (), 2)


class Resume(unittest.TestCase):
    def test_N3_first_eligible_after_observed_completion(self):
        self.assertEqual(decide(EMITTED, CURRENT), Recovery("resume", "S2"))
        self.assertEqual(decide(EMITTED, replace(CURRENT, completed=())),
                         Recovery("block", "reconcile completion"))

    def test_N3_wrong_task_workspace_or_effect(self):
        for key in ("task", "workspace", "effect_id", "obstacle"):
            with self.subTest(key=key):
                self.assertEqual(decide(replace(EMITTED, **{key: "other"}), CURRENT),
                                 Recovery("block", "reconcile identity"))

    def test_N3_drift_reopens_affected_gates(self):
        for change, gates in [({"plan": "p2"}, "2"), ({"spec": "s2"}, "1+2"),
                              ({"plan": "p2", "spec": "s2"}, "1+2")]:
            with self.subTest(change=change):
                self.assertEqual(decide(EMITTED, replace(CURRENT, **change)), Recovery("renew", gates))

    def test_N3_stale_checkpoint_even_with_current_grants(self):
        for spec, plan, gates in [("s1", "p2", "2"), ("s2", "p1", "1+2")]:
            live = replace(CURRENT, spec=spec, plan=plan, gate1=("exports", spec),
                           gate2=("exports", spec, plan, "S2"))
            with self.subTest(spec=spec, plan=plan):
                self.assertEqual(decide(EMITTED, live), Recovery("renew", gates))
                refreshed = replace(EMITTED, spec=spec, plan=plan)
                self.assertEqual(decide(refreshed, live), Recovery("resume", "S2"))

    def test_N3_checkpoint_cannot_restore_permission(self):
        for change, gates in [({"gate1": None}, "1+2"), ({"gate2": None}, "2"),
                              ({"gate2": ("exports", "s1", "p1", "S3")}, "2")]:
            self.assertEqual(decide(EMITTED, replace(CURRENT, **change)), Recovery("renew", gates))

    def test_N3_unknown_and_persisted_writes(self):
        for effect in (None, "unknown", "pending", "applied"):
            with self.subTest(effect=effect):
                state = replace(CURRENT, effect=effect)
                for request in ("resume", "retry", "alternative"):
                    self.assertEqual(decide(EMITTED, state, request, failure="transient",
                                            safe=True, reason="independent read"),
                                     Recovery("block", "reconcile effects"))

    def test_N3_stale_verdict_or_changed_tree(self):
        for change in [dict(verified=None), dict(verified="r0"), dict(revision="r2")]:
            self.assertEqual(decide(EMITTED, replace(CURRENT, **change)),
                             Recovery("block", "reverify revision"))


class Attempts(unittest.TestCase):
    def test_N3_transient_then_distinct_alternative_across_resumes(self):
        self.assertEqual(decide(EMITTED, CURRENT, "retry", failure="transient", safe=True),
                         Recovery("retry", "S2"))
        saved = replace(EMITTED, history=("retry",), remaining=1)
        live = replace(CURRENT, history=("retry",), remaining=1)
        self.assertEqual(decide(saved, live, "retry", failure="transient", safe=True),
                         Recovery("block", "retry limit"))
        self.assertEqual(decide(saved, live, "alternative", failure="transient", safe=True,
                                distinct=True, reason="inspect the durable receipt"), Recovery("alternative", "S2"))
        done = dict(history=("retry", "alternative"), remaining=0)
        for action in ("retry", "alternative"):
            self.assertEqual(decide(replace(saved, **done), replace(live, **done), action,
                                    failure="transient", safe=True, reason="another check"),
                             Recovery("block", "retry limit"))

    def test_N3_deterministic_or_unsafe_attempt(self):
        for failure, safe in [("deterministic", True), ("transient", False), ("unknown", True)]:
            self.assertEqual(decide(EMITTED, CURRENT, "retry", failure=failure, safe=safe),
                             Recovery("block", "need safe transient evidence"))
        self.assertEqual(decide(EMITTED, CURRENT, "alternative", safe=True, reason=" "),
                         Recovery("block", "justify a safe alternative"))

    def test_N3_reset_and_uncertain_history(self):
        used = replace(CURRENT, history=("retry",), remaining=1)
        for checkpoint in (EMITTED, replace(EMITTED, history=None),
                           replace(EMITTED, history=("retry",), remaining=2)):
            self.assertEqual(decide(checkpoint, used), Recovery("block", "reconcile budget"))

    def test_N3_stricter_limit_survives_handoff(self):
        for saved, live in [(replace(EMITTED, remaining=0), CURRENT),
                            (EMITTED, replace(CURRENT, remaining=0))]:
            self.assertEqual(decide(saved, live, "retry", failure="transient", safe=True),
                             Recovery("block", "retry limit"))

    def test_N3_no_disguised_retry(self):
        used = dict(history=("alternative",), remaining=1)
        saved, live = replace(EMITTED, **used), replace(CURRENT, **used)
        self.assertEqual(decide(saved, live), Recovery("block", "classify attempt"))
        self.assertEqual(decide(saved, live, "alternative", safe=True, distinct=True,
                                reason="check elsewhere"), Recovery("block", "retry limit"))
        self.assertEqual(decide(EMITTED, CURRENT, "alternative", safe=True, reason="same method"),
                         Recovery("block", "justify a safe alternative"))
        self.assertEqual(decide(EMITTED, CURRENT, failure="deterministic"),
                         Recovery("block", "classify attempt"))

    def test_N3_invalid_budget_and_terminal_plan(self):
        for remaining in (None, True, -1, 3):
            self.assertEqual(decide(EMITTED, replace(CURRENT, remaining=remaining)),
                             Recovery("block", "reconcile budget"))
        for order in [(), ("S1", "S1"), ("S2", "S1")]:
            self.assertEqual(decide(EMITTED, replace(CURRENT, ordered=order)),
                             Recovery("block", "reconcile completion"))
        self.assertEqual(decide(EMITTED, replace(CURRENT, ordered=("S1",), effect="applied")),
                         Recovery("stop", "no pending slice"))
        self.assertEqual(decide(EMITTED, replace(CURRENT, ordered=("S1",), effect=None)),
                         Recovery("block", "reconcile effects"))
