"""Replay a real discount regression in disposable projects with trusted local inputs."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/panda-correct"
FIXTURES = ROOT / "tests/fixtures"
GUARD = (FIXTURES / "correct/check_discount.py").read_bytes()
OLD = (FIXTURES / "scenario-coverage/checkout/cart.py").read_bytes()
FIXED = OLD.replace(b"amount > 100", b"amount >= 100")
CHALLENGE = FIXED.replace(b"enabled and ", b"")
SOURCES = dict(old=OLD, fixed=FIXED, challenge=CHALLENGE)
SCOPE = dict(repository="checkout", invariant="promotion")
FAILURES = {"old": {"threshold": "expected 90, got 100"},
            "challenge": {"disabled": "expected 100, got 90"}}
REPLAY = runpy.run_path(str(SKILL / "scripts/guard.py"))["replay"]


def pins(guard=GUARD):
    return {k: sha256(v).hexdigest() for k, v in dict(SOURCES, guard=guard).items()}


def observe(guard, source):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "cart.py").write_bytes(source)
        (folder / "check_discount.py").write_bytes(guard)
        result = subprocess.run([sys.executable, "-I", "-B", "check_discount.py"],
                                cwd=tmp, capture_output=True, timeout=10)
        if result.stderr:
            raise ValueError("unexpected diagnostic")
        data = json.loads(result.stdout)
        if data["observed"]["below"] != 99:
            raise ValueError("valid neighbor changed")
        return result.returncode, {name: data["failures"].get(name) for name in data["observed"]}


def inputs():
    event = dict(**SCOPE, occurrence="A", revision=pins()["old"], evidence="log/A")
    warning = dict(**SCOPE, revision=pins()["fixed"], cases=["threshold", "disabled"])
    return dict(**SCOPE, selected=True, authorized=True, guard=GUARD, pins=pins(),
                reports=[event, dict(event, evidence="review/A"),
                         dict(event, occurrence="B", evidence="log/B")],
                sources=SOURCES.copy(), failures=deepcopy(FAILURES), neighbor="below", run=observe,
                warnings={"both": warning, "partial": dict(warning, cases=["threshold", "refund"]),
                          "wrong": dict(warning, invariant="tax"), "empty": dict(warning, cases=[]),
                          "unrelated": dict(warning, repository="other"), "unknown": {},
                          "stale": dict(warning, revision=pins()["old"]),
                          "only_green": dict(warning, cases=["below"])})


class Correct(unittest.TestCase):
    def test_explicit_selection_and_distinct_occurrences_before_any_execution(self):
        args = inputs()
        run = Mock(side_effect=AssertionError("must not run"))
        args["run"] = run
        first, repeated, other = args["reports"]
        for change, status in [
            (dict(selected=False), "INACTIVE"), (dict(selected=1), "INACTIVE"),
            (dict(authorized=False), "DENIED"), (dict(authorized="yes"), "DENIED"),
            (dict(reports=[first, repeated]), "INSUFFICIENT"),
            (dict(reports=[first, dict(other, repository="other")]), "INSUFFICIENT"),
            (dict(reports=[first, dict(other, invariant="unrelated")]), "INSUFFICIENT"),
            (dict(reports=[first, dict(other, occurrence="A", revision="later")]), "INSUFFICIENT"),
            (dict(pins=dict(pins(), fixed=pins()["old"])), "STALE"),
            (dict(sources=dict(SOURCES, challenge=OLD)), "INCONCLUSIVE"),
            (dict(guard=GUARD + b"\n"), "STALE"),
            (dict(reports=[dict(first, revision="unbound"), dict(other, revision="later")]), "STALE"),
        ]:
            with self.subTest(status=status):
                result = REPLAY(**(args | change))
                self.assertEqual(result["status"], status)
                self.assertEqual(result["candidates"], [])
        for k in first:
            with self.assertRaises(ValueError):
                REPLAY(**(args | dict(reports=[dict(first, **{k: " "}), other])))
        run.assert_not_called()

    def test_replay_one_guard_and_retain_incomplete_warnings(self):
        args = inputs()
        initial = deepcopy(args)
        result = REPLAY(**args)
        self.assertEqual(result["status"], "VERIFIED")
        self.assertEqual(result["key"], ("checkout", "promotion"))
        self.assertEqual(result["revisions"], pins())
        self.assertEqual(set(result["incidents"]), {"A", "B"})
        self.assertEqual(len(result["incidents"]["A"]), 2)
        self.assertEqual(result["candidates"], ["both"])
        for lane, expected in (("old", 1), ("fixed", 0), ("challenge", 1)):
            observed = result["runs"][lane]
            self.assertEqual(observed["exit"], expected)
            self.assertIsNone(observed["cases"]["below"])
            self.assertEqual({k: v for k, v in observed["cases"].items() if v},
                             FAILURES.get(lane, {}))
        self.assertEqual(args, initial)

    def test_equivalent_reports_keep_one_executable_rule(self):
        args = inputs()
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            for reports in (args["reports"], list(reversed(args["reports"][:1] + args["reports"]))):
                result = REPLAY(**(args | dict(reports=reports)))
                self.assertEqual(result["status"], "VERIFIED")
                rule = project / ("-".join(result["key"]) + ".py")
                if not rule.exists():
                    with rule.open("xb") as file:
                        file.write(args["guard"])
                self.assertEqual(sha256(rule.read_bytes()).hexdigest(), result["revisions"]["guard"])
            self.assertEqual(list(project.iterdir()), [project / "checkout-promotion.py"])
            for lane, code in (("old", 1), ("fixed", 0), ("challenge", 1)):
                (project / "cart.py").write_bytes(SOURCES[lane])
                run = subprocess.run([sys.executable, "-I", "-B", rule.name], cwd=project,
                                     capture_output=True, timeout=10)
                self.assertEqual((run.returncode, run.stderr), (code, b""))
                self.assertEqual(json.loads(run.stdout)["failures"], FAILURES.get(lane, {}))

    def test_survivor_reopens_guard_and_reinstates_warnings(self):
        args = inputs()
        weak = GUARD.replace(b"if type(value)", b'if case == "disabled": continue\n        if type(value)')
        self.assertEqual(observe(weak, OLD)[0], 1)
        self.assertEqual(observe(weak, FIXED)[0], 0)
        self.assertEqual(observe(weak, CHALLENGE)[0], 0)
        for guard, status in [(GUARD, "VERIFIED"), (weak, "SURVIVED"), (GUARD, "VERIFIED")]:
            result = REPLAY(**(args | dict(guard=guard, pins=pins(guard))))
            self.assertEqual(result["status"], status)
            retained = set(args["warnings"]) - set(result["candidates"])
            self.assertEqual("both" in retained, status == "SURVIVED")
            self.assertIn("partial", retained)

    def test_unavailable_native_does_not_erase_executed_fallback(self):
        native = dict(**SCOPE, status="PROVEN", verified=True, compatible=True,
                      revision=pins()["fixed"], evidence="reviewed native report")
        for change in [dict(status=s) for s in ("UNAVAILABLE", "DENIED", "INCONCLUSIVE",
                                                "SURVIVED", "ACCEPT")] + [
            dict(revision=pins()["old"]), dict(evidence=""), dict(compatible=False),
            dict(repository="other"), dict(invariant="tax"), dict(verified=1), {}
        ]:
            row = native | change
            with self.subTest(change=change):
                result = REPLAY(**inputs(), native=row)
                self.assertEqual(result["native"], row)
                self.assertEqual(result["fallback"], "VERIFIED")
                self.assertEqual([r["exit"] for r in result["runs"].values()], [1, 0, 1])
                self.assertEqual(result["status"], "OPEN" if change else "VERIFIED")
                self.assertEqual(result["candidates"], [] if change else ["both"])

    def test_green_or_unrelated_failure_cannot_prove_detection(self):
        args = inputs()
        green = dict(threshold=None, below=None, disabled=None)
        old = green | FAILURES["old"]
        for observations, status in [
            ([(0, green)], "MISMATCH"), ([(1, dict(old, threshold="loader"))], "MISMATCH"),
            ([(1, old), (1, old)], "MISMATCH"), ([(1, dict(old, below="changed"))], "MISMATCH"),
            ([(1, old), (0, green), (1, old)], "MISMATCH"),
            ([(1, FAILURES["old"])], "INCONCLUSIVE"), ([(True, old)], "INCONCLUSIVE"),
            ([(2, old)], "INCONCLUSIVE"), ([(0, old)], "INCONCLUSIVE"),
            ([FileNotFoundError()], "INCONCLUSIVE"), ([TimeoutError()], "INCONCLUSIVE"),
        ]:
            run = Mock(side_effect=observations)
            result = REPLAY(**(args | dict(run=run)), native=dict(
                **SCOPE, status="PROVEN", revision=pins()["fixed"], verified=True,
                compatible=True, evidence="separate proof"))
            self.assertEqual(result["status"], status)
            self.assertEqual(result["candidates"], [])
        for changes in [dict(neighbor="threshold"), dict(failures={"old": {}})]:
            with self.assertRaises(ValueError):
                REPLAY(**(args | changes))

    def test_only_terminal_handoffs_and_full_membership(self):
        def read(path):
            return json.loads((ROOT / path).read_bytes())

        name = "panda-correct"
        catalog = read("bin/public-catalog.json")
        self.assertEqual(catalog[name]["mode"], "user-only")
        self.assertEqual(catalog[name]["tier"], "orchestrator")
        self.assertEqual(sum(r["mode"] == "user-only" for r in catalog.values()), 9)
        profiles = read("profiles.json")["profiles"]
        self.assertEqual([k for k, v in profiles.items() if name in v["members"]], ["full"])
        edges = read("contracts/composition.json")["edges"]
        self.assertEqual([(r["from"], r["kind"]) for r in edges if r["to"] == name],
                         [("panda-lead", "handoff"), ("panda-skill-lab", "handoff")])
        self.assertFalse(any(r["from"] == name for r in edges))
        self.assertFalse(any(name in r["collaborators"] for r in catalog.values()))


class ReaderBinding(unittest.TestCase):
    def test_offline_validator_tracks_current_readers(self):
        # Catalog changes also change the optional validator within a suite version.
        builder = runpy.run_path(str(ROOT / "validator/build.py"))
        dependencies = dict(builder["dependency_pins"]())
        readers = {dest: sha256((ROOT / src).read_bytes()).hexdigest()
                   for src, dest in builder["reader_files"]()}
        self.assertIn("scripts/catalog.py", readers)
        payload = json.dumps([dependencies, readers], separators=(",", ":")).encode()
        expected = sha256(payload).hexdigest()
        cli = (ROOT / "bin/validator.js").read_text().splitlines()
        self.assertIn(f"const readerDigest = '{expected}';", cli,
                      "Rebuild and review the pin in docs/validator-distribution.md")
