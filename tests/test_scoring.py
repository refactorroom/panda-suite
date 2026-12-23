import runpy
import tempfile
import unittest
from pathlib import Path

from scripts.catalog import ROOT, read_json
from scripts.score_pairs import PINS, defects, score_pairs


class Scores(unittest.TestCase):
    def test_comparable(self):
        pins = {k: "x" for k in PINS}
        rubric = dict(version="x", weights={"a": 1}, required=["a"])
        records = []
        for i, (a, b) in enumerate([(1, 0), (0, 1), (0, 0), (1, 1), (1, 1)]):
            base = dict(
                scores={"a": a},
                violations=[],
                pins=dict(pins, repeat=i),
                isolated=True,
                resources=[],
            )
            treatment = dict(base, scores={"a": b}, resources=["digest"])
            records.append(dict(baseline=base, treatment=treatment))
        records[3]["treatment"]["leak"] = True
        records[4]["treatment"]["pins"] = dict(pins, repeat=4, access="different")
        result = next(iter(score_pairs(records, rubric).values()))
        self.assertEqual(
            [result[k] for k in ("win", "loss", "tie", "n", "excluded")], [1, 1, 1, 3, 2]
        )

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
