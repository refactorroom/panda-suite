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

    def test_context(self):
        from scripts.validate_worker import validate_worker_input
        import tempfile
        from pathlib import Path

        rendered = (ROOT / "contracts/worker-contract.md").read_text().split("```")[1][4:]
        parent = dict(json.loads(rendered), step_worker=False, final_reviewer=False)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            self.assertFalse(validate_worker_input(rendered, parent, root=root))
            for bad in (
                None,
                {},
                dict(parent, step_worker=True),
                dict(parent, max_tokens=True),
                dict(parent, read_paths=["other"]),
            ):
                self.assertTrue(validate_worker_input(rendered, bad, root=root))
            (root / "src").symlink_to(root)
            self.assertTrue(validate_worker_input(rendered, parent, root=root))


class WorkerV2(unittest.TestCase):
    def setUp(self):
        self.brief = json.loads((ROOT / "tests/fixtures/workers/review.json").read_text())
        self.parent = dict(
            access="write", read_paths=["src"], owns_paths=["src"], step_worker=False,
            final_reviewer=False, max_tokens=4000, max_turns=8,
        )

    def errors(self, *, raw=None, root=ROOT, **changes):
        from scripts.validate_worker import validate_worker_input

        if raw is None:
            raw = json.dumps(dict(self.brief, **changes))
        return validate_worker_input(raw, self.parent, root=root)

    def test_closed_contract(self):
        self.assertFalse(self.errors())
        for field in self.brief:
            with self.subTest(field=field):
                self.assertTrue(self.errors(raw=json.dumps({k: v for k, v in self.brief.items() if k != field})))
        for change in [
            dict(goal="  "), dict(done_check="\t"), dict(role="manager"), dict(objective="old"),
            dict(constraints=[]), dict(constraints=[" "]), dict(file_pointers=[]),
            dict(stop_conditions=self.brief["stop_conditions"][:-1]), dict(logs="trace"),
            dict(schema_version=2.0), dict(schema_version=True), dict(schema_version=3),
            dict(max_turns=8.0), dict(max_tokens=True), dict(max_turns=0),
            dict(max_turns=9), dict(max_tokens=4001), dict(role="review", access="write", owns_paths=["src"]),
        ]:
            with self.subTest(change=change):
                self.assertTrue(self.errors(**change))
        self.assertTrue(self.errors(raw='{"role":"feature",'+json.dumps(self.brief)[1:]))
        self.assertTrue(self.errors(raw='{"goal":"other",'+json.dumps(self.brief)[1:]))

    def test_authority(self):
        write = dict(role="feature", access="write", owns_paths=["src/orders"])
        self.assertFalse(self.errors(**write))
        self.assertTrue(self.errors(**dict(write, owns_paths=["other"])))
        for flag in ("final_reviewer", "step_worker"):
            self.parent[flag] = True
            self.assertTrue(self.errors(**write))
            self.parent[flag] = False
        self.parent["step_worker"] = True
        self.assertTrue(self.errors())

    def test_pointer_containment(self):
        import tempfile
        from pathlib import Path

        for path in ("src/orders2", "src/other", "src/orders/../secret", "/etc", "src/orders/*",
                     "src/orders//file", "src/orders/a:1", "src/orders/\\a", "src/orders/\nlog"):
            with self.subTest(path=path):
                self.assertTrue(self.errors(file_pointers=[path]))
        self.assertTrue(self.errors(read_paths=["other"], file_pointers=["other/file"]))
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / "src/orders").mkdir(parents=True)
            self.assertFalse(self.errors(root=root))
            (root / "src/orders/index.py").symlink_to(root)
            self.assertTrue(self.errors(root=root))

    def test_summaries_only(self):
        self.assertFalse(self.errors(goal="Debug the error handling and trace failures"))
        for dump in (
            '{"level":"error","message":"timeout"}',
            "INFO request started\nERROR retry failed",
            "Traceback (most recent call last):",
            "```py\nprint(1)\n```",
            "def run(): return False",
            "[ERROR] backend timeout",
            "[2026-12-24 12:00:00] warn: internal fixture",
            '127.0.0.1 - - [24/Dec/2026:10:00:01 +0000] "GET /health HTTP/1.1" 200 10',
        ):
            for field in ("goal", "constraints", "done_check", "non_goals", "escalation"):
                with self.subTest(field=field, dump=dump):
                    self.assertTrue(self.errors(**{field: [dump] if isinstance(self.brief[field], list) else dump}))

    def test_rendered_budget(self):
        import warnings

        for size, warn, invalid in [(1400, False, False), (1401, True, False),
                                    (2000, True, False), (2001, False, True)]:
            with warnings.catch_warnings(record=True) as notices:
                warnings.simplefilter("always")
                raw = json.dumps(self.brief).ljust(size)
                self.assertEqual(bool(self.errors(raw=raw)), invalid)
                self.assertEqual(bool(notices), warn)


class RolePreferences(unittest.TestCase):
    def setUp(self):
        self.brief = json.loads((ROOT / "tests/fixtures/workers/review.json").read_text())
        self.parent = dict(self.brief, step_worker=False, final_reviewer=True)
        folder = ROOT / "tests/fixtures/roles"
        self.project = json.loads((folder / "project.json").read_text())["roles"]
        self.user = json.loads((folder / "user.json").read_text())["roles"]
        self.host = {"reasoning": ["small", "medium", "large", "unlimited"], "model": ["user-hint"]}

    def resolve(self, **options):
        from scripts.worker_roles import resolve_worker

        return resolve_worker(json.dumps(self.brief), self.parent, root=ROOT, **options)

    def test_precedence_and_caps(self):
        roles = ["investigation", "bug_fix", "feature", "refactor", "review", "mechanical_sweep"]
        self.assertEqual(set(self.project), set(roles))
        for role in roles:
            self.brief["role"] = role
            for reasoning in self.host["reasoning"]:
                with self.subTest(role=role, reasoning=reasoning):
                    user = {role: {"reasoning": reasoning}}
                    result = self.resolve(project=self.project, user=user, host=self.host)
                    self.assertEqual(result["effective"], {"reasoning": reasoning, "model": None})
                    self.assertEqual(result["max_tokens"], 4000)
                    self.assertEqual(result["max_turns"], 8)
                    self.assertEqual(result["source"], "user")
        result = self.resolve(project=self.project, user=self.user, host=self.host)
        self.assertEqual(result["source"], "project")
        self.assertEqual(result["effective"]["reasoning"], "small")

    def test_disclosed_fallback(self):
        self.assertEqual(self.resolve()["source"], "host")
        for host in (None, {}, {"model": ["project-hint"]}):
            result = self.resolve(project=self.project, user=self.user, host=host)
            self.assertEqual(result["requested"], self.user["review"])
            self.assertEqual(result["effective"], {"reasoning": None, "model": None})
            self.assertEqual(set(result["reasons"]), {"reasoning", "model"})
        result = self.resolve(user=self.user, host={"model": ["user-hint"]})
        self.assertEqual(result["effective"], {"reasoning": None, "model": "user-hint"})
        self.assertIn("reasoning", result["reasons"])
        self.assertEqual(self.resolve(user=self.user, host=self.host)["effective"], self.user["review"])

    def test_invalid_preferences_and_denied_briefs(self):
        for bad in ([], {"other": {"reasoning": "medium"}}, {"review": {}},
                    {"review": {"reasoning": "huge"}}, {"review": {"reasoning": "large", "model": " "}},
                    {"feature": {"reasoning": "small", "access": "write"}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.resolve(project=bad, user=self.user)
        for change in (dict(max_turns=7), dict(max_tokens=3999), dict(step_worker=True),
                       dict(read_paths=["different"])):
            self.parent.update(change)
            with self.assertRaises(ValueError):
                self.resolve(user=self.user, host=self.host)
            self.parent.update(self.brief, step_worker=False)
