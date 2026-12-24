import unittest

from scripts.validate_plan_dag import ROOT, frontier, parse_plan, read_json


class Workflow(unittest.TestCase):
    def test_embedded(self):
        self.assertEqual(
            parse_plan((ROOT / "contracts/plan-graph.md").read_text(), root=ROOT)["plan_id"],
            "orders",
        )
        graph = read_json(ROOT / "tests/fixtures/plans/diamond.json")
        for capacity in [1, 2]:
            done = set()
            while batch := frontier(graph, done, set(), set(), capacity):
                if len(batch) > 1:
                    self.assertFalse(frontier(graph, done, set(), set(batch), capacity))
                done.update(batch)
            self.assertEqual(done, {"T1", "T2", "T3", "T4"})
