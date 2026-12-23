import json
import unittest

from scripts.validate_worker import ROOT, validate_brief


class Workers(unittest.TestCase):
    def test_boundary(self):
        brief = json.loads((ROOT / "contracts/worker-contract.md").read_text().split("```")[1][4:])
        parent = dict(brief, access="write", owns_paths=["src"], final_reviewer=True)

        def verify(obj, **changes):
            return validate_brief(obj, dict(parent, **changes), json.dumps(obj))

        self.assertFalse(verify(brief))
        for k in brief:
            self.assertTrue(verify({x: y for x, y in brief.items() if x != k}), k)
        for change in [
            dict(principles=["P9"]),
            dict(owns_paths=["src"]),
            dict(max_turns=10),
            dict(access="write"),
            dict(access="write", owns_paths=["src"]),
            dict(read_paths=["src/orders/../keys"]),
            dict(max_tokens=4001),
        ]:
            self.assertTrue(verify(dict(brief, **change)))
        self.assertTrue(verify(brief, step_worker=True))
        exact = json.dumps(brief).ljust(2000)
        with self.assertWarns(UserWarning):
            self.assertFalse(validate_brief(brief, parent, exact))
        self.assertTrue(validate_brief(brief, parent, exact + " "))
