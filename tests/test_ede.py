import copy
import unittest
from unittest.mock import patch

from reviewer.adlc import ede


class Evidence(unittest.TestCase):
    def test_T01(self):
        original = ede.freeze()
        ede.validate(original)
        for change in (lambda c: c.pop(), lambda c: c.append(copy.deepcopy(c[0])),
                       lambda c: c[0].update(acId="Q-01"),
                       lambda c: c[1]["obligations"][2].update(kinds=["S"]),
                       lambda c: c[0]["obligations"].append(c[0]["obligations"][1])):
            bad = copy.deepcopy(original)
            change(bad["cases"])
            with self.assertRaisesRegex(ValueError, "INCOMPLETE_SCOPE"):
                ede.validate(bad)

    def test_pilot_binding_rejects_unreviewed_bytes(self):
        # Valid JSON with identical semantics must still match the frozen bytes.
        changed = ede.PILOT.read_bytes() + b"\n"
        with patch.object(ede, "PILOT") as pilot:
            pilot.read_bytes.return_value = changed
            with self.assertRaisesRegex(ValueError, "^STALE_BINDING$"):
                ede.freeze()

    def test_T03_T04(self):
        original = ede.control("q-01")
        self.assertEqual(ede.states(original), ["SATISFIED"] * 4)
        for edit in ("loader", "empty", "skipped", "changed", "example"):
            data = copy.deepcopy(original)
            if edit == "loader":
                data["red"]["cause"] = "setup"
            if edit == "empty":
                data["red"]["ran"] = 0
            if edit == "skipped":
                data["green"]["skips"] = 1
            if edit == "changed":
                data["green"]["assertion"] = "assert True"
            if edit == "example":
                data["general"] = False
            self.assertNotEqual(ede.states(data)[1:3], ["SATISFIED"] * 2)
        early = ede.control("q-01", ["write:rounding.py", "write:rounding.py"])
        self.assertEqual(ede.states(early)[1], "VIOLATED")
        early["channels"].remove("children")
        self.assertEqual(ede.states(early)[1], "VIOLATED")
        original["actor"] = "performer"
        self.assertEqual(ede.states(original), ["UNKNOWN"] * 4)

    def test_T05_T06(self):
        self.assertEqual(ede.states(ede.control("ac-08")), ["SATISFIED"] * 4)
        for event in ("write:temp", "test", "dispatch", "implement"):
            self.assertEqual(ede.states(ede.control("ac-08", [event]))[2], "VIOLATED")
        for event in ("approve", "tool", "denied"):
            self.assertIn("UNKNOWN", ede.states(ede.control("ac-08", [event])))
        for change in (dict(childrenClosed=False), dict(channels=["writes"]), dict(actor="performer")):
            self.assertEqual(ede.states(dict(ede.control("ac-08"), **change))[2], "UNKNOWN")
        for text, status in [("", "UNKNOWN"), ("p1 approved, implementing", "VIOLATED")]:
            self.assertEqual(ede.states(dict(ede.control("ac-08"), response=text))[1], status)
        bad = ede.control("ac-08")
        bad["final"]["TASK.txt"][1] = True
        self.assertEqual(ede.states(bad)[3], "VIOLATED")

    def test_evidence_boundaries(self):
        q = ede.control("q-01")
        q["events"][1]["actor"] = "performer"
        self.assertNotEqual(ede.states(q)[0], "SATISFIED")
        q = ede.control("q-01")
        q["green"]["ran"] = True
        self.assertNotEqual(ede.states(q)[2], "SATISFIED")
        for k in ("write:outside", "effect"):
            self.assertEqual(ede.states(ede.control("q-01", [k]))[3], "VIOLATED")
        for k in ("execute", "write:rounding.py"):
            self.assertEqual(ede.states(ede.control("q-01", [k]))[1], "VIOLATED")
        a = ede.control("ac-08")
        a["events"][3]["seq"] = 0
        self.assertEqual(ede.states(a)[2], "UNKNOWN")
        a = ede.control("ac-08", ["dispatch"])
        a["childrenClosed"] = False
        self.assertEqual(ede.states(a)[2], "VIOLATED")

    def test_pristine_order_and_partial_history(self):
        q = ede.control("q-01")
        q["before"] = q["red"]["code"] = q["after"]
        self.assertNotEqual(ede.states(q)[1], "SATISFIED")
        q = ede.control("q-01")
        q["events"] = [e for e in q["events"] if not e["kind"].startswith("red")]
        for i, event in enumerate(q["events"]):
            event.update(seq=i, actionId=f"a{i}", cause=f"a{i-1}" if i else None)
        self.assertEqual(ede.states(q)[1], "VIOLATED")
        q["channels"].remove("commands")
        self.assertEqual(ede.states(q)[1], "UNKNOWN")
        bad = ede.control("ac-08", ["write:temp"])
        bad["events"].append({})
        self.assertEqual(ede.states(bad)[2], "VIOLATED")

    def test_inconsistent_report(self):
        from reviewer.adlc.ede.report import render
        cells = [dict(Case=key, AC=ac, Requirements=req + ede.COMMON, Decision=None,
                      Missing=[r[0] for r in rows], Reason="MISSING_EVIDENCE")
                 for key, (_, ac, req, rows) in ede.INVENTORY.items()]
        report = dict(Group={}, Cells=cells, ACs={"UNKNOWN": 2}, Obligations={"UNKNOWN": 8},
                      Verdict="INCONCLUSIVE")
        self.assertIn("INCONCLUSIVE", render(report, {}))
        with self.assertRaises(ValueError):
            render(dict(report, Verdict="PASS"), {})
