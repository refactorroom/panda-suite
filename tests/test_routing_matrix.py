import unittest
from collections import Counter

from scripts.catalog import read_json
from scripts.evaluation_manifest import digest
from scripts.routing_matrix import (
    DATA,
    ELIGIBLE,
    build_matrix,
    cases_for,
    check_matrix,
    sha,
)


class Matrix(unittest.TestCase):
    def setUp(self):
        self.pins = {
            "host": "mock",
            "model": "test",
            "sampling": "fixed",
            "tools": "local",
            "access": "read-only",
            "rubric": "v1",
            "seconds": 10,
            "turns": 1,
            "tokens": 100,
        }
        self.cases = cases_for(
            {n: sha("synthetic-" + n) for n in ELIGIBLE}, sha("synthetic fixture")
        )

    def test_freeze(self):
        rows = build_matrix(self.cases, self.pins, 17)
        self.assertEqual(len(rows), 852)
        self.assertEqual(
            Counter(r["stratum"] for r in self.cases),
            {
                "eligible": 78,
                "boundary": 26,
                "neutral": 8,
                "implicit": 15,
                "explicit": 15,
            },
        )
        self.assertEqual(
            len(
                {
                    (
                        x["pins"]["case"],
                        x["pins"]["variant"],
                        x["pins"]["repeat"],
                        x["arm"],
                    )
                    for x in rows
                }
            ),
            852,
        )
        for a, b in zip(rows[::2], rows[1::2]):
            self.assertEqual(a["pins"], b["pins"])
            self.assertNotEqual(a["arm"], b["arm"])
        replay = read_json(DATA / "replay.json")
        self.assertEqual([c["id"] for c in replay], [f"{i:02d}" for i in range(1, 45)])
        for a, b in zip(replay[:5], replay[-5:]):
            self.assertEqual("$" + a["target"] + " " + a["prompt"], b["prompt"])
        self.assertEqual(digest(rows), (DATA / "synthetic.sha256").read_text().strip())
        check_matrix(rows, self.cases, self.pins, 17)

    def test_drift(self):
        rows = build_matrix(self.cases, self.pins, 17)
        for bad in (
            rows[:-1],
            rows + [rows[0]],
            rows[1:] + [rows[1]],
            [rows[0] | {"pins": rows[0]["pins"] | {"tools": "changed"}}] + rows[1:],
        ):
            with self.assertRaises(ValueError):
                check_matrix(bad, self.cases, self.pins, 17)
        for change in (
            {"prompt": sha("bad")},
            {"answer_key": "leak"},
            {"target": "panda-clean"},
        ):
            with self.assertRaises(ValueError):
                build_matrix([self.cases[0] | change] + self.cases[1:], self.pins, 17)

    def test_history_is_independent_of_installed_catalog(self):
        import runpy
        from unittest.mock import patch
        from scripts import routing_matrix

        def frozen_only(path):
            self.assertNotEqual(path.name, "public-catalog.json")
            return read_json(path)

        with patch("scripts.catalog.read_json", side_effect=frozen_only):
            cohort = runpy.run_path(routing_matrix.__file__, run_name="scripts._isolated_matrix")
            rows = cohort["build_matrix"](self.cases, self.pins, 17)
        self.assertEqual(digest(rows), (DATA / "synthetic.sha256").read_text().strip())
        self.assertIn("panda-lead", cohort["ELIGIBLE"])
        self.assertNotIn("panda-design", cohort["ELIGIBLE"])
        self.assertEqual(routing_matrix.INTAKE_PROTECTED - cohort["PROTECTED"],
                         {"panda-lead", "panda-examine", "panda-verify-bootstrap", "panda-correct"})
        self.assertEqual(len(routing_matrix.INTAKE_ELIGIBLE), 26)
        for skill in ("plan", "execute", "refactor", "design"):
            self.assertIn("panda-" + skill, routing_matrix.INTAKE_ELIGIBLE)

    def test_changed_replay_identity_rejected_before_scheduling(self):
        from unittest.mock import patch

        def drift(path):
            data = read_json(path)
            if path.name == "replay.json":
                data[0]["id"] = "other"
            return data

        with patch("scripts.routing_matrix.read_json", side_effect=drift):
            with self.assertRaisesRegex(ValueError, "cohort drift"):
                cases_for({n: sha("synthetic-" + n) for n in ELIGIBLE}, sha("fixture"))
