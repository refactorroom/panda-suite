import unittest
from scripts.evaluation_manifest import validate_exposure, digest, PINS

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
