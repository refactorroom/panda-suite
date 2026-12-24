"""Offline guidance controls only. No claim about live binaries."""

import unittest
import json
from reviewer.verification_compat import conversion_result, required_result
from pathlib import Path
from reviewer.loop import contract


class Compatibility(unittest.TestCase):
    def test_guidance(self):
        docs = " ".join(
            " ".join(p.read_text().split())
            for p in (
                Path("skills/panda-evaris/SKILL.md"),
                Path("skills/panda-evaris/references/invaris-integration.md"),
                Path("skills/panda-invaris/SKILL.md"),
            )
        )
        for claim in (
            "0.5.0 is the Linux CI pin",
            "0.5.2 is accepted only",
            "ERROR/TOOL_MISSING",
            "PATH_UNSAFE",
            "--test-id",
            "Missing, skipped or duplicate selections exit 2",
            "validity-result tsc",
            "inconclusive setup failures",
            "baseline explain",
            "source-authorization.json",
            "REJECT fails",
            "REFUSE, ERROR or UNAVAILABLE is inconclusive",
            "ACCEPT cannot erase failed or missing task criteria",
        ):
            self.assertIn(claim, docs)

    def test_native_alone(self):
        scope = dict(
            workflowId="w",
            sliceId="s",
            spec="s",
            plan="p",
            environment="e",
            policy="p",
            revision="r",
        )
        event = dict(scope, loopId="l", attemptIds=["1"], status="OBSERVING")
        fixtures = json.loads(
            Path("tests/fixtures/verification-compat/observations.json").read_text()
        )
        for row in fixtures["verification"]:
            native = required_result(row["verification"])
            task = row["task"]
            observed = dict(
                scope,
                grants=True,
                independent=True,
                ordered=True,
                current=True,
                critical=False,
                results={"c": dict(native=native, task=task)},
            )
            state, reasons = contract.assess(
                [event], observed=observed, required={"c": {"native", "task"}}
            )
            actual = (
                "PASS"
                if state == "ACCEPTED"
                else ("FAIL" if any(reason[-1] == "FAIL" for reason in reasons) else "INCONCLUSIVE")
            )
            self.assertEqual(actual, row["expected"], row)
        samples = fixtures["conversions"]
        self.assertEqual(
            [conversion_result(x) for x in samples],
            ["FAIL", "INCONCLUSIVE", "INCONCLUSIVE", "INCONCLUSIVE", "INVALID", "INCONCLUSIVE"],
        )
        self.assertEqual(conversion_result(dict(samples[0], testIds=["A", "B"])), "INCONCLUSIVE")
