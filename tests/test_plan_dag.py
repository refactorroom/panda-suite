import json
import unittest
from pathlib import Path

from scripts.validate_plan_dag import frontier, parse_plan, validate_graph


class Graph(unittest.TestCase):
    def setUp(self):
        self.g = json.loads(Path("tests/fixtures/plans/diamond.json").read_text())

    def test_diamond(self):
        self.assertFalse(validate_graph(self.g, Path.cwd()))
        self.assertEqual(frontier(self.g, {"T1"}, set(), set(), 2), ["T2", "T3"])
        self.assertEqual(frontier(self.g, {"T1"}, set(), set(), 1), ["T2"])
        self.assertEqual(frontier(self.g, {"T1", "T2"}, set(), {"T3"}, 2), [])
        self.g["tasks"][2]["read_paths"] = ["SRC/B/file"]
        self.assertEqual(frontier(self.g, {"T1"}, set(), set(), 2), ["T2"])
        self.assertEqual(frontier(self.g, {"T1"}, {"T2"}, set(), 2), [])

    def test_invalid(self):
        row = self.g["tasks"][2]
        for key, values in {
            "owns_paths": [["src/b/file"], ["./bad"], ["a/../b"], ["a//b"], ["/tmp"], ["src/*"]],
            "depends_on": [["T4"], ["T8"], ["T3"], ["T1", "T1"]],
            "extra": [True],
        }.items():
            old = row.get(key)
            for val in values:
                row[key] = val
                self.assertTrue(validate_graph(self.g, Path.cwd()), val)
            row[key] = old
        self.assertIsNone(parse_plan("ordinary plan"))
        with self.assertRaises(ValueError):
            parse_plan('## Task graph\n\n```json\n{"id":1,"id":2}\n```')
