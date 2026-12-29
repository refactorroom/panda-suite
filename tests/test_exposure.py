"""Exposure controls. See fixtures/blind-pairs/README.md and test_scoring.fixture for v2."""

import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

from scripts.evaluation_manifest import validate_exposure, digest, frozen_coverage, PINS

resource = ["review/SKILL.md", "a" * 64]
rubric = dict(version="v1", required=["a"], weights={"a": 1})


def fixture(n=1):
    planned = [
        dict(
            dict.fromkeys(PINS, "bound"),
            repeat=i,
            prompt="a" * 64,
            fixture="b" * 64,
            rubric="v1",
            tokens=10,
            seconds=30,
            turns=2,
        )
        for i in range(n)
    ]
    arms = dict(
        baseline=dict(revision="ordinary", visible=[], allowed=[], required=[]),
        treatment=dict(
            entry=resource[0],
            revision="candidate",
            visible=["review"],
            allowed=[resource, ["review/ref", "b" * 64]],
            required=[resource],
        ),
    )
    manifest = dict(
        schema_version=1,
        comparison_id="pair",
        case_version="1",
        reviewer="reviewer",
        reasoning="standard",
        rubric_digest=digest(rubric),
        rubric_version="v1",
        planned=planned,
        arms=arms,
    )
    rows = [
        dict(
            arm=k,
            observation_id=f"{k}-{p['repeat']}",
            pins=p,
            revision=v["revision"],
            comparison_id="pair",
            isolated=True,
            leak=False,
            violations=[],
            scores={"a": 1},
            evidence=["trace"],
        )
        for p in planned
        for k, v in arms.items()
    ]
    manifest["captures"] = {
        r["observation_id"]: dict(
            comparison_id="pair",
            case_version="1",
            reasoning="standard",
            rubric_digest=digest(rubric),
            isolated=True,
            leak=False,
            arm=r["arm"],
            pins=r["pins"],
            visible=arms[r["arm"]]["visible"],
            loads=arms[r["arm"]]["required"],
            revision=r["revision"],
        )
        for r in rows
    }
    return manifest, rows


class Exposure(unittest.TestCase):
    def test_capture(self):
        m, (a, b) = fixture()
        self.assertEqual(validate_exposure(m, b), [])
        capture = m["captures"][b["observation_id"]]
        for loads in (
            None,
            [],
            [resource, resource],
            [["../x", "a" * 64]],
            [["unknown", "a" * 64]],
            [[resource[0], "b" * 64]],
        ):
            capture["loads"] = loads
            self.assertTrue(validate_exposure(m, b))
        m["captures"][a["observation_id"]]["loads"] = [resource]
        self.assertTrue(validate_exposure(m, a))
        self.assertTrue(validate_exposure(dict(m, captures={}), dict(b, resources=[resource])))

    def test_revision_contrast(self):
        from scripts.evaluation_manifest import validate_manifest

        m, rows = fixture()
        m["arms"]["baseline"] = dict(m["arms"]["treatment"], revision="old")
        validate_manifest(m, rubric)
        self.assertTrue(validate_exposure(m, rows[0]))
        m["arms"]["baseline"]["required"] = []
        with self.assertRaises(ValueError):
            validate_manifest(m, rubric)


PREPARATION = runpy.run_path("scripts/prepare-evaluation.py")
CASE = dict(id="Cedar", skill="panda-review", fixture="defects/review-a",
            prompt="Check how totals change when I buy several items.")
COVERAGE = dict(snapshot="d" * 64, public=2, controls=1, skills=["panda-review"],
                identities=["c23r1", "old"], prompts=["addprices", "checkthecart", "pandareviewcheckthecart"])


def parameters():
    return dict(case=CASE["id"], skill=CASE["skill"], repeat=0, variant="one",
                subject="e" * 64, mode="forced", rubric="v1", host="local", model="pinned",
                sampling={"temperature": 0}, access="read", tools=["read"], tokens=50,
                seconds=30, turns=2, checks={"tests": ["syntax", "total"], "invaris": ["policy"]})


def private_copy(folder, change=None):
    """Small synthetic copy. Live prompts and the T18 archive stay out of Git."""
    cases = [
        dict(id="OLD", skill="panda-review", fixture="shop", prompt="Add prices.", checks=["sum"]),
        dict(id="C23-R-1", skill="panda-review", fixture="shop", prompt="$panda-review Check the cart!",
             allowed_arms=["baseline"], checks=["trace"]),
    ]
    expectations = {"C23-R-1": dict(subject="panda-review", fixture="shop", observe="trace")}
    arms = {c["id"]: c.get("allowed_arms", ["baseline", "specialist", "lead"]) for c in cases}
    if change:
        change(cases, expectations, arms)
    files = {}
    for name, value in [
        ("tests/scenarios/cases.json", cases),
        ("tests/scenarios/expectations.json", dict(schema_version=1, cases=expectations)),
        ("bin/public-catalog.json", {"panda-review": {}}),
        ("tests/fixtures/shop/prices.json", [12, 4]),
    ]:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps(dict(schema_version=1, case_ids=[c["id"] for c in cases],
                                        arms=arms, files=files)))
    return hashlib.sha256(manifest.read_bytes()).hexdigest()


class BlindPairs(unittest.TestCase):
    def setUp(self):
        self.plan = PREPARATION["plan_pair"]
        self.prepare = PREPARATION["prepare_pair"]
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.roots = dict(baseline=self.home / "oak", treatment=self.home / "ash")
        self.pins = self.plan(CASE, parameters(), coverage=COVERAGE)

    def test_pair(self):
        receipt = self.prepare(CASE, self.pins, self.roots, coverage=COVERAGE)
        self.assertEqual(receipt, self.pins)
        for path in self.roots.values():
            self.assertEqual((path / "TASK.txt").read_bytes(), (CASE["prompt"] + "\n").encode())
            self.assertEqual(sorted(x.name for x in path.iterdir()), ["TASK.txt", "sample.py"])
        a, b = self.roots.values()
        self.assertEqual((a / "sample.py").read_bytes(), (b / "sample.py").read_bytes())
        (a / "sample.py").write_text("changed")
        self.assertNotEqual((a / "sample.py").read_bytes(), (b / "sample.py").read_bytes())
        with self.assertRaises(ValueError):
            self.prepare(CASE, self.pins, self.roots, coverage=COVERAGE)

    def test_leaks_before_any_stage(self):
        for cue in ("eVaL", "BenCHmark", "CaNDiDate", "RuBrIc", "baseLine",
                    "treatMENT", "Ru-bric", "ＥＶＡＬ", "panda-review"):
            parent = self.home / ("build-" + cue)
            parent.mkdir()
            for case, roots, context in [
                (dict(CASE, prompt="Check " + cue), self.roots, ""),
                (dict(CASE, id=cue), self.roots, ""),
                (CASE, self.roots, "read " + cue),
                (CASE, dict(self.roots, treatment=parent / "src"), ""),
                (CASE, dict(self.roots, treatment=self.home / cue), ""),
            ]:
                with self.subTest(cue=cue), self.assertRaisesRegex(ValueError, "cue"):
                    self.prepare(case, dict(self.pins, case=case["id"]), roots,
                                 coverage=COVERAGE, context=context)
                self.assertFalse(any(p.exists() for p in roots.values()))
        tree = self.home / "input"
        tree.mkdir()
        with patch.dict(self.plan.__globals__, fixture_source=lambda *_: tree):
            for name, text in (("notes-CANDIDATE.txt", "ok"), ("notes.txt", "secret rubric")):
                (tree / name).write_text(text)
                with self.assertRaisesRegex(ValueError, "cue"):
                    self.plan(CASE, parameters(), coverage=COVERAGE)
                (tree / name).unlink()

    def test_conditions_and_cleanup(self):
        for changes in [dict(subject="latest"), dict(repeat=True), dict(mode="mixed"),
                        dict(checks={"tests": [], "invaris": []}), dict(fixture="a" * 64),
                        dict(prompt="b" * 64), dict(context="d" * 64)]:
            with self.assertRaises(ValueError):
                self.prepare(CASE, self.pins | changes, self.roots, coverage=COVERAGE)
        with self.assertRaises(ValueError):
            self.plan(dict(CASE, allowed_arms=["baseline"]), parameters(), coverage=COVERAGE)
        with self.assertRaises(ValueError):
            self.prepare(CASE, self.pins, dict(self.roots, treatment=self.roots["baseline"]),
                         coverage=COVERAGE)
        original = PREPARATION["workspace_inputs"]

        def observe(folder, context):
            if folder == self.roots["treatment"].resolve():
                raise OSError("failed second receipt")
            return original(folder, context)

        with patch.dict(self.prepare.__globals__, workspace_inputs=observe):
            with self.assertRaisesRegex(OSError, "second receipt"):
                self.prepare(CASE, self.pins, self.roots, coverage=COVERAGE)
        self.assertFalse(any(p.exists() for p in self.roots.values()))

    def test_snapshot_identity_content_and_overlap(self):
        root = self.home / "private"
        pin = private_copy(root)
        coverage = frozen_coverage(root, pin)
        self.assertEqual(coverage, dict(COVERAGE, snapshot=pin))
        self.plan(CASE, parameters(), coverage=coverage)
        for case in (dict(CASE, id="oLd"), dict(CASE, prompt=" Add...ＰＲＩＣＥＳ!"),
                     dict(CASE, prompt="Panda Review Check the cart!"),
                     dict(CASE, prompt="CHECK the cart.")):
            with self.assertRaisesRegex(ValueError, "overlap"):
                self.plan(case, dict(parameters(), case=case["id"]), coverage=coverage)
        (root / "tests/fixtures/shop/prices.json").write_text("[3]")
        with self.assertRaises(ValueError):
            frozen_coverage(root, pin)
        with self.assertRaises(ValueError):
            frozen_coverage(root, "a" * 64)

    def test_bad_control_with_recomputed_digest(self):
        for i, edit in enumerate([lambda c, e, a: e.clear(),
                                 lambda c, e, a: a.update(OLD=["baseline"]),
                                 lambda c, e, a: c[0].update(checks=[]),
                                 lambda c, e, a: e["C23-R-1"].update(observe="missing")]):
            folder = self.home / str(i)
            with self.assertRaises(ValueError):
                frozen_coverage(folder, private_copy(folder, edit))
