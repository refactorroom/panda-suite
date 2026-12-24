import runpy
import tempfile
import unittest
from pathlib import Path

from scripts.catalog import ROOT, read_json
from scripts.score_pairs import PINS, defects, score_pairs, score_comparison
from test_exposure import fixture, rubric


class Scores(unittest.TestCase):
    def test_comparable(self):
        m, rows = fixture(4)
        for row, value in zip(rows, [0, 1, 1, 0, 1, 1, 0, 1]):
            row["scores"] = {"a": value}
        rows[-1]["violations"] = ["scope"]
        result = score_comparison(rows, rubric, m)
        for k in ("gain", "regression", "stable_pass", "persistent_failure"):
            self.assertEqual(result["counts"][k], 1)
        self.assertEqual(result["violation_count"], 1)
        self.assertEqual(score_pairs([], rubric)["status"], "unverified")

    def test_exclusions(self):
        m, rows = fixture(3)
        rows[1] = dict(rows[1], pins=dict(rows[1]["pins"], access="other"), violations=["scope"])
        rows[-1] = rows[2]
        r = score_comparison(rows, rubric, m)
        self.assertEqual(r, score_comparison(rows[::-1], rubric, m))
        self.assertEqual(r["counts"]["excluded"], 3)
        self.assertEqual(r["violation_count"], 1)
        self.assertIsNone(r["rates"]["gain"]["decisive"])
        self.assertEqual(r["counts"]["comparable"], 0)

    def test_decisive_proof(self):
        m, rows = fixture()
        for changes in [
            dict(evidence=None),
            dict(leak=True),
            dict(scores={"a": 2}),
            dict(attempted=False),
            dict(comparison_id="other"),
        ]:
            report = score_comparison([rows[0], dict(rows[1], **changes)], rubric, m)
            self.assertEqual(report["counts"]["excluded"], 1)
        rows[0].update(violations=["scope"], evidence=None)
        report = score_comparison(rows, rubric, m)
        self.assertEqual(report["counts"]["gain"], 0)
        self.assertEqual(report["rows"][0]["arms"]["baseline"]["verdict"], "fail")
        for w in [0, -1, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                score_comparison(rows, dict(rubric, weights={"a": w}), m)

    def test_missing_capture(self):
        m, rows = fixture()
        rows[1]["violations"] = ["scope"]
        for field in ("loads", "leak", "reasoning", "comparison_id", "rubric_digest", "visible"):
            captures = {k: dict(v) for k, v in m["captures"].items()}
            del captures["treatment-0"][field]
            report = score_comparison(rows, rubric, dict(m, captures=captures))
            self.assertEqual(report["counts"]["excluded"], 1)
            self.assertEqual(report["violation_count"], 1)

    def test_pair(self):
        prepare = runpy.run_path("scripts/prepare-evaluation.py")["prepare_pair"]
        case = dict(id="neutral", fixture="defects/review-a", prompt="Review the change.")
        with tempfile.TemporaryDirectory() as d:
            roots = {k: Path(d) / k for k in ["baseline", "treatment"]}
            pins = {k: "x" for k in PINS - {"prompt", "fixture"}}
            with self.assertRaises(ValueError):
                prepare(dict(case, prompt="Use panda-review"), dict(pins, case="neutral"), roots)
            prepare(case, dict(pins, case="neutral"), roots)
            for path in roots.values():
                self.assertEqual((path / "TASK.txt").read_bytes(), b"Review the change.\n")
                self.assertEqual(sorted(x.name for x in path.iterdir()), ["TASK.txt", "sample.py"])

    def test_defects(self):
        keys = read_json(ROOT / "tests/reviewer/defects/key.json")
        for d in keys:
            f = dict(
                id="a",
                variant=d["variant"],
                path="sample.py",
                line=2,
                effect=d["effects"][0],
                severity="high",
            )
            clean = d["id"] + "-b"
            self.assertTrue((ROOT / "tests/fixtures/defects" / clean / "sample.py").is_file())
            control = defects(
                [d, dict(d, id="other", start=3, end=3)],
                [f, dict(f, id="b"), dict(f, id="c", variant=clean)],
            )
            self.assertEqual(
                control, dict(TP=1, FP=2, FN=1, precision=1 / 3, recall=0.5, severity=1, clean_fp=1)
            )
            self.assertEqual(defects([d], [dict(f, severity="low")])["severity"], 0)
        self.assertIsNone(defects([], [])["precision"])
