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
        self.assertIsNone(parse_plan("ordinary plan", root=Path.cwd()))
        with self.assertRaises(ValueError):
            parse_plan('## Task graph\n\n```json\n{"id":1,"id":2}\n```', root=Path.cwd())

    def test_strict(self):
        import tempfile

        task = self.g["tasks"][0]
        self.g["tasks"] = [task]
        task["verify_cmd"] = None
        md = (
            "- [ ] **T1** — Check a\n  A1 Expect result\n  Manual action: Read receipt\n  Manual expected: Paid\n## Task graph\n```json\n"
            + json.dumps(self.g)
            + "\n```"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.assertEqual(parse_plan(md, root=root), self.g)
            self.assertIsNone(parse_plan("````\n" + md + "\n````", root=root))
            self.assertEqual(
                parse_plan(md.replace("## Task graph", "## Task graph ##"), root=root), self.g
            )
            for bad in [
                md + "\n\n```json\n{}\n```",
                md.replace("Check a", "Check another", 1),
                md.replace("Manual action:", "no manual"),
                md.replace("Paid", "TODO"),
                md.replace("A1 Expect", "A11 Expect"),
                md + "\n- [x] T1 — Check a",
            ]:
                with self.assertRaises(ValueError):
                    parse_plan(bad, root=root)
            manual = md.replace('"integration_cmd": "check all"', '"integration_cmd": null')
            with self.assertRaises(ValueError):
                parse_plan(manual, root=root)
            parse_plan(
                manual + "\nManual integration action: Inspect\nManual integration expected: OK",
                root=root,
            )
            (root / "src").symlink_to(root)
            with self.assertRaises(ValueError):
                parse_plan(md, root=root)
