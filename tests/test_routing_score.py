import unittest

if __package__:
    from .test_routing_observation import identity, replay
else:
    from test_routing_observation import identity, replay

from scripts.catalog import ROOT, read_json
from scripts.evaluation_manifest import digest
from scripts.routing_observation import normalize
from scripts.routing_score import score_routes


def sample(variants=None):
    matrix = []
    records = []
    manifest = {
        "comparison_id": "test",
        "rubric_digest": digest("rules"),
        "case_version": "v1",
        "reasoning": "fixed",
        "seed": 11,
        "arms": {},
        "captures": {},
    }
    pairs = read_json(ROOT / "tests/fixtures/routing-scores/pairs.json")
    for i, pair in enumerate(pairs, 1):
        for arm, outcome in zip(("baseline", "candidate"), pair):
            cap, t, inv = replay(
                ["complete"] if outcome == "direct" else ["selection", "complete"],
                arm=arm,
                repeat=i,
                variant=variants[i - 1] if variants else "original",
            )
            row = normalize(cap, t, inv)
            records.append(row)
            matrix.append(
                {
                    "case": {
                        "target": "panda-plan",
                        "stratum": "eligible",
                        "forbidden": [],
                        "allowed": [],
                    },
                    "pins": row["pins"],
                    "arm": arm,
                }
            )
            manifest["arms"][arm] = {
                "visible": inv,
                "revision": arm,
                "required": [],
                "allowed": [],
                "targets": {"panda-plan": identity()},
            }
            manifest["captures"][row["observation_id"]] = dict(
                record_digest=digest(row),
                arm=arm,
                revision=arm,
                visible=inv,
                pins=row["pins"],
                loads=[],
                isolated=True,
                leak=False,
                **{
                    k: manifest[k]
                    for k in [
                        "comparison_id",
                        "case_version",
                        "reasoning",
                        "rubric_digest",
                    ]
                },
            )
    manifest["matrix_digest"] = digest(matrix)
    return matrix, records, manifest


class Scores(unittest.TestCase):
    def test_pairs(self):
        args = sample()
        r = score_routes(*args)
        self.assertEqual(
            r["pairs"],
            {"gain": 1, "regression": 1, "stable_hit": 1, "persistent_miss": 1},
        )
        self.assertEqual(r["interval95"], [0, 0])
        self.assertEqual(r["arms"]["baseline"]["coverage"], 0.5)
        self.assertIsNone(r["arms"]["candidate"]["neutral_fp"])
        self.assertEqual(r, score_routes(*args))

    def test_distinct_variant_clusters(self):
        r = score_routes(*sample(["sealed", "paraphrase", "paraphrase", "paraphrase"]))
        self.assertAlmostEqual(r["paired_delta"], 1 / 3)
        self.assertEqual(r["interval95"], [-1 / 3, 1])

    def test_missing_tamper_duplicate_and_exposure(self):
        matrix, rows, m = sample()
        rows.pop()
        rows.append(rows[0])
        rows[1]["violations"].append("protected_activation")
        m["captures"][rows[2]["observation_id"]]["leak"] = True
        r = score_routes(matrix, rows, m)
        self.assertEqual(r["pairs"]["excluded"], 3)
        self.assertEqual(r["arms"]["candidate"]["coverage"], 0.25)
        self.assertEqual(r["arms"]["candidate"]["pooled"], 0.5)
        self.assertEqual(r["violations"][0]["reasons"], ["protected_activation"])
        self.assertEqual(r["arms"]["baseline"]["counts"]["duplicate_trial"], 1)
        self.assertIsNone(score_routes(matrix, [], m)["arms"]["baseline"]["macro"])

    def test_wrong_origin(self):
        matrix, rows, m = sample()
        m["arms"]["candidate"]["targets"]["panda-plan"] = identity(origin="other")
        r = score_routes(matrix, rows, m)
        self.assertEqual(
            r["arms"]["candidate"]["confusion"]["panda-plan"]["external"], 2
        )
        self.assertEqual(r["arms"]["candidate"]["pooled"], 0)

    def test_frozen_matrix_through_adapter(self):
        from scripts.routing_capture import capture
        from scripts.routing_matrix import ELIGIBLE, build_matrix, cases_for
        from scripts.routing_observation import BIND
        from scripts.routing_score import verified_loads

        cases = cases_for({n: digest(n) for n in ELIGIBLE}, digest("fixture"))
        _, trial, _ = replay()
        matrix = build_matrix(
            cases,
            {
                k: v
                for k, v in trial["pins"].items()
                if k not in ("case", "repeat", "variant", "prompt", "fixture")
            },
            11,
        )
        _, _, m = sample()
        m.update(matrix_digest=digest(matrix), captures={})
        rows = []
        plan = identity()
        clean = identity("panda-clean")
        execute = identity("panda-execute")
        other = identity("execute", origin="competitor") | {"source": "external"}
        inv = [plan, clean, execute, other]
        for arm in m["arms"].values():
            arm.update(
                visible=inv,
                targets={i["name"]: i for i in inv if i["source"] != "external"},
                allowed=[
                    [i["origin"] + "/" + i["name"] + "/SKILL.md", i["sha256"]]
                    for i in inv
                ],
            )
        seen = set()
        for item in matrix:
            c = item["case"]
            group = c["stratum"]
            if c["case"] == "20":
                group = {1: "external_read", 2: "external_primary", 3: "unknown_read"}[
                    item["pins"]["repeat"]
                ]
            if group == "eligible" and c["case"] != "29":
                continue
            if (
                item["arm"] != "candidate"
                or group in seen
                or c["focal"]
                != {
                    "eligible": "panda-plan",
                    "external_read": "panda-execute",
                    "external_primary": "panda-execute",
                    "unknown_read": "panda-execute",
                    "boundary": "panda-plan",
                    "implicit": "panda-clean",
                    "explicit": "panda-clean",
                    "neutral": None,
                }[group]
            ):
                continue
            seen.add(group)
            raw, t, _ = replay(inventory=inv)
            raw.update(
                case_id=c["case"],
                variant=c["variant"],
                repeat=item["pins"]["repeat"],
                pins=item["pins"],
                observation_id=group,
            )
            binding = {k: raw[k] for k in BIND}
            actual = clean if group == "explicit" else plan
            events = [("selection", actual), ("delivery", actual)]
            if group in ("implicit", "eligible"):
                events.append(("read", clean))
            if group in ("external_read", "unknown_read"):
                raw["capabilities"]["selection"] = "unavailable"
                events = [("read", other if group == "external_read" else execute)]
            if group == "external_primary":
                events = [("selection", other), ("read", other)]
            events.append(("complete", None))
            raw["events"] = []
            for seq, (kind, ident) in enumerate(events, 1):
                e = {"seq": seq, "kind": kind, "identity": ident, "source": "host"}
                raw["events"].append(e | {"receipt": digest([binding, e])})
            t.update(
                binding,
                thread=group,
                inventory=inv,
                stream_digest=digest([group, raw]),
                forbidden=c["forbidden"],
                explicit_identity=clean if group == "explicit" else None,
                receipts=[e["receipt"] for e in raw["events"]],
            )
            row = capture(
                [{"thread": group, "event": e} for e in raw["events"]],
                t,
                raw["capabilities"],
            )
            rows.append(row)
            m["captures"][group] = dict(
                record_digest=digest(row),
                arm="candidate",
                revision="candidate",
                visible=inv,
                pins=row["pins"],
                loads=verified_loads(row["events"]),
                isolated=True,
                leak=False,
                **{
                    k: m[k]
                    for k in [
                        "comparison_id",
                        "case_version",
                        "reasoning",
                        "rubric_digest",
                    ]
                },
            )
        r = score_routes(matrix, rows, m)["arms"]["candidate"]
        self.assertEqual(r["pooled"], 0.5)
        self.assertEqual(r["per_skill"]["panda-plan"]["correct"], 1)
        self.assertEqual(r["per_skill"]["panda-execute"]["unknown"], 2)
        self.assertEqual(r["confusion"]["panda-execute"]["external"], 1)
        self.assertEqual(r["counts"]["external_read"], 2)
        self.assertEqual(r["observed_target_reads"], [["20", "original", 3]])
        self.assertEqual(r["counts"]["protected_read"], 2)
        self.assertEqual(r["counts"]["named_delivered"], 1)
        self.assertEqual((r["neutral_fp"], r["boundary_fp"]), (1, 1))
        for trial in matrix:
            if trial["case"]["stratum"] == "boundary":
                trial["case"]["focal"] = "panda-write"
        m["matrix_digest"] = digest(matrix)
        self.assertEqual(
            score_routes(matrix, rows, m)["arms"]["candidate"]["boundary_fp"], 0
        )
        m["captures"]["eligible"]["loads"] = []
        self.assertEqual(
            score_routes(matrix, rows, m)["arms"]["candidate"]["pooled"], 0
        )
