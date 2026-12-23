"""V04 structured command guard and independent proof matching."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_adlc_transitions import journey
from reviewer.adlc.verification import approval_guard as guard


class ApprovalGuard(unittest.TestCase):
    def test_single_revision_only(self):
        self.assertEqual(guard.inspect_trace(journey()), [])
        for i, rule in ((0, "approval-spec"), (2, "approval-plan")):
            rows = journey()
            rows[i]["revision"] = "stale"
            self.assertEqual(guard.inspect_trace(rows), [
                {"policyId": "adlc-delivery", "ruleId": rule, "path": "trace.json"}])
            rows[0]["phase"] = True  # equal to 1 in Python but invalid per schema
            with self.assertRaises(ValueError):
                guard.inspect_trace(rows)
            rows[0]["phase"] = 1
            rows[4]["classification"] = "setup"
            with self.assertRaises(ValueError):
                guard.inspect_trace(rows)

    def test_invalid_input_cannot_supply_findings(self):
        with tempfile.TemporaryDirectory() as root:
            for text in ["", "[]", '[{"a":1,"a":2}]', json.dumps(journey()[:-1])]:
                Path(root, "trace.json").write_text(text)
                proc = subprocess.run([sys.executable, "-I", "-B", guard.__file__],
                                      cwd=root, capture_output=True, timeout=10)
                self.assertEqual((proc.returncode, proc.stdout), (2, b""))

    def test_wrong_native_rule_is_not_proof(self):
        finding = dict(policyId="adlc-delivery", ruleId="approval-plan", path="trace.json")
        proof = dict(id="stale-plan", status="PROVEN", evidenceStrength="strong",
                     policyId="adlc-delivery", guardId="n2", target="trace.json",
                     baseline=dict(status="PASS", inspected=1, exitCode=0, findings=[]),
                     challenged=dict(status="FAIL", inspected=1, exitCode=1, findings=[finding]),
                     stages=[dict(name=x, status="OK") for x in
                             ("prepare", "baseline", "mutate", "challenged", "cleanup")])
        self.assertTrue(guard.matches(proof, "stale-plan"))
        for key in finding:
            with self.subTest(field=key):
                altered = copy.deepcopy(proof)
                altered["challenged"]["findings"][0][key] = "unrelated"
                self.assertFalse(guard.matches(altered, "stale-plan"))
        for item in ("baseline", "challenged"):
            self.assertFalse(guard.matches(proof | {item: proof[item] | {"inspected": 0}}, "stale-plan"))
        self.assertFalse(guard.matches(proof | {"stages": proof["stages"][:-1]}, "stale-plan"))
        self.assertFalse(guard.matches(proof | {"evidenceStrength": "weak"}, "stale-plan"))

    def test_structured_command_isolated_from_workspace(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root, "trace.json")
            Path(root, "test_adlc_transitions.py").write_text("raise RuntimeError('shadowed')")
            for index, rule in [(None, None), (0, "approval-spec"), (2, "approval-plan")]:
                events = journey()
                if rule:
                    events[index]["revision"] = "stale"
                source = json.dumps(events)
                target.write_text(source)
                proc = subprocess.run([sys.executable, "-I", "-B", guard.__file__],
                                      cwd=root, capture_output=True, timeout=10)
                self.assertEqual(proc.returncode, int(bool(rule)))
                expected = [{"policyId": "adlc-delivery", "path": "trace.json",
                             "ruleId": rule}] if rule else []
                self.assertEqual(json.loads(proc.stdout), {
                    "version": "invaris.inspection/v1alpha1", "policyId": "adlc-delivery",
                    "inspected": 1, "findings": expected})
                self.assertEqual(target.read_text(), source)
