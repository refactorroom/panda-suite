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


class VersionTwo(unittest.TestCase):
    def setUp(self):
        self.graph = json.loads(Path("tests/fixtures/plans/diamond-v2.json").read_text())
        self.a, self.b, self.c, self.d = self.graph["tasks"]

    def test_closed_versions_and_criteria(self):
        self.assertEqual(validate_graph(self.graph), [])
        for version in (None, 1, 2.0, True, 3, "2"):
            self.assertTrue(validate_graph(dict(self.graph, schema_version=version)))
        for key in ("scope", "shared_mutable_state", "acceptance_check"):
            row = self.a.copy()
            del row[key]
            self.assertTrue(validate_graph(dict(self.graph, tasks=[row])))
        for edit in (
            dict(scope="  "), dict(shared_mutable_state=None), dict(shared_mutable_state=[" "]),
            dict(shared_mutable_state=["db:x", "db:x"]), dict(shared_mutable_state=["db:X", "database:x"]),
            dict(acceptance_check=dict(kind="command", command="wrong")),
            dict(acceptance_check=dict(kind="command", command="check a", extra=True)),
            dict(verify_cmd=None), dict(verify_cmd="TODO", acceptance_check=dict(kind="command", command="TODO")),
            dict(acceptance=["integration"]), dict(depends_on=["absent"]), dict(depends_on=["A"]),
        ):
            with self.subTest(edit=edit):
                self.assertTrue(validate_graph(dict(self.graph, tasks=[dict(self.a, **edit)])))
        self.assertTrue(validate_graph(dict(self.graph, tasks=[self.a, dict(self.a, title="Other")])))
        self.assertTrue(validate_graph(dict(self.graph, tasks=[dict(self.a, depends_on=["D"]), self.b, self.c, self.d])))

    def test_manual(self):
        self.a.update(verify_cmd=None, acceptance_check=dict(kind="manual", action="Open a receipt", expected="Paid"))
        graph = dict(self.graph, tasks=[self.a], integration_cmd=None)
        start = (f"- [ ] A — {self.a['title']}\n  A1\n  Manual action: Open a receipt\n"
                 "  Manual expected: Paid\nManual integration action: Check the views\n"
                 "Manual integration expected: Match\n## Task graph\n```json\n")
        md = start + json.dumps(graph) + "\n```"
        self.assertEqual(parse_plan(md, root=Path.cwd()), graph)
        for value in ("Paid", "Open a receipt", "Manual integration expected:"):
            with self.assertRaises(ValueError):
                parse_plan(md.replace(value, "else", 1), root=Path.cwd())

    def test_capacity_and_live_constraints(self):
        def pick(active=(), blocked=(), limit=2):
            return frontier(self.graph, {"A"}, active, blocked, limit)
        self.graph["tasks"].reverse()
        self.assertEqual(pick(), ["B", "C"])
        self.assertEqual(pick(blocked={"B"}), ["C"])
        self.assertEqual(pick({"C"}, limit=1), [])
        self.assertEqual(pick({"B"}), ["C"])
        self.assertEqual(pick(limit=0), [])
        self.c["read_paths"] = ["SRC/B/input"]
        self.assertEqual(pick(), ["B"])
        self.assertEqual(pick({"C"}), [])
        self.c["read_paths"] = []
        for alias in ("DB:Billing", "database:billing", "alias:unresolved", "unknown"):
            self.c["shared_mutable_state"] = [alias]
            self.assertEqual(pick(), ["B"])
            self.assertEqual(pick({"C"}), [])
        self.b["shared_mutable_state"] = []
        self.assertEqual(pick({"C"}), [])
        self.c["shared_mutable_state"] = []
        self.assertEqual(pick(), ["B", "C"])

    def test_live_files_and_resources(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.assertFalse(validate_graph(self.graph, root))
            (root / "src").symlink_to(root)
            self.assertTrue(validate_graph(self.graph, root))
        for left, right in (("port:8080", "port:08080"), ("fixture:shared", "Fixture:Shared"),
                            ("service:lease", "service:lease")):
            self.b["shared_mutable_state"] = [left]
            self.c["shared_mutable_state"] = [right]
            self.assertEqual(frontier(self.graph, {"A"}, (), (), 2), ["B"])
        self.b["shared_mutable_state"] = ["unknown"]
        self.c["shared_mutable_state"] = []
        self.assertEqual(frontier(self.graph, {"A"}, (), (), 2), ["B"])
        self.assertEqual(frontier(self.graph, {"A"}, {"B"}, (), 2), [])

    def test_project_aliases(self):
        from scripts.validate_plan_dag import resolve_resources

        self.c["shared_mutable_state"] = ["service:store"]
        normalized = resolve_resources(self.graph, {"service:store": "db:primary", "db:primary": "db:billing"})
        self.assertEqual(frontier(normalized, {"A"}, (), (), 2), ["B"])
        self.assertEqual(self.c["shared_mutable_state"], ["service:store"])
        with self.assertRaises(ValueError):
            resolve_resources(self.graph, {"service:store": "db:billing", "db:billing": "service:store"})

    def test_untrustworthy_alias_maps_stop_even_when_unused(self):
        from scripts.validate_plan_dag import resolve_resources

        before = json.dumps(self.graph)
        for aliases in (
            None, [], "alias:store", {"alias:store": None}, {"alias:store": ""}, {"alias:store": " "}, {1: "db:x"},
            {"": "db:x"}, {"unknown:x": "db:x"},
            {"alias:store": "db:x", "ALIAS: Store": "db:x"}, {"database:x": "db:y", "db:X": "db:z"},
            {"alias:unused": "alias:unused"}, {"cache:a": "cache:b", "cache:b": "cache:a"},
        ):
            with self.subTest(aliases), self.assertRaises(ValueError):
                resolve_resources(self.graph, aliases)
        self.assertEqual(json.dumps(self.graph), before)
        self.assertEqual(resolve_resources(self.graph, {"cache:a": "cache:b"}), self.graph)

    def test_serial_and_parallel(self):
        for limit, expected in [(1, [["A"], ["B"], ["C"], ["D"]]), (2, [["A"], ["B", "C"], ["D"]])]:
            batches = []
            done = set()
            while batch := frontier(self.graph, done, (), (), limit):
                batches.append(batch)
                done.update(batch)
            self.assertEqual(batches, expected)

    def test_multiple_unresolved_handles(self):
        from scripts.validate_plan_dag import resolve_resources

        self.c["shared_mutable_state"] = ["alias:store", "alias:listener"]
        self.assertFalse(validate_graph(self.graph))
        self.assertEqual(frontier(self.graph, {"A"}, (), (), 2), ["B"])
        graph = resolve_resources(self.graph, {"alias:store": "db:shipping", "alias:listener": "port:8080"})
        self.assertEqual(frontier(graph, {"A"}, (), (), 2), ["B", "C"])
