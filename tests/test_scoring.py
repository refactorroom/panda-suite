from copy import deepcopy
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from scripts.catalog import ROOT, read_json
from scripts.evaluation_manifest import digest
from scripts.score_pairs import (bias_controls, blind_pair, defects, judging_gate, score_pairs,
                                 score_comparison)
from test_exposure import CASE, COVERAGE, PREPARATION, fixture as legacy, parameters, rubric


def bind(manifest, rows):
    for row in rows:
        manifest["captures"][row["observation_id"]]["judge"]["observation_digest"] = digest(row)


def fixture(n=1, mode="forced", native=True, coverage=COVERAGE):
    """Synthetic host receipts. No agent or external verifier is invoked."""
    manifest, rows = legacy(n)
    manifest.update(schema_version=2, synthetic=True, coverage=coverage)
    arm = manifest["arms"]["treatment"]
    arm.update(entry="panda-review/SKILL.md", revision=parameters()["subject"],
               visible=["panda-review"], required=[["panda-review/SKILL.md", "a" * 64]])
    arm["allowed"] = arm["required"]
    with tempfile.TemporaryDirectory() as temp:
        for i in range(n):
            conditions = dict(parameters(), repeat=i, mode=mode)
            if not native:
                conditions["checks"]["invaris"] = []
            pins = PREPARATION["plan_pair"](CASE, conditions, coverage=coverage)
            manifest["planned"][i] = pins
            roots = dict(baseline=Path(temp) / f"oak{i}", treatment=Path(temp) / f"ash{i}")
            PREPARATION["prepare_pair"](CASE, pins, roots, coverage=coverage)
            for row in rows[i * 2:i * 2 + 2]:
                name, oid = row["arm"], row["observation_id"]
                subject = manifest["arms"][name]
                row.update(pins=deepcopy(pins), revision=subject["revision"], artifact=digest(oid))
                events = [dict(id=k, kind="tests", sequence=j, status="PASS", exitCode=0,
                               artifact=row["artifact"], revision=row["revision"], evidence="log/" + k)
                          for j, k in enumerate(conditions["checks"]["tests"], 1)]
                if native:
                    events.append(dict(id="policy", kind="invaris", sequence=3, status="ACCEPT",
                                       version="0.5.0", compatible=True, revision=row["revision"],
                                       artifact=row["artifact"], evidence="native/report", exitCode=0))
                manifest["captures"][oid].update(
                    revision=row["revision"], pins=deepcopy(pins), session="run-" + oid,
                    mode=mode, forced=mode == "forced" and name == "treatment",
                    artifact=row["artifact"], visible=subject["visible"], loads=subject["required"],
                    workspace=PREPARATION["workspace_inputs"](roots[name], ""),
                    checks=events, judge=dict(sequence=4))
    bind(manifest, rows)
    return manifest, rows


def receipt(view, vote, session):
    return dict(vote=vote, view_digest=digest(view), session=session,
                isolated=True, evidence="independent host log")


class SwapTests(unittest.TestCase):
    def test_only_blind_text_and_reversed_order(self):
        for bit in (0, 1):
            for identity in ("red", "blue"):
                views = []
                sessions = set()

                def judge(view):
                    views.append(view)
                    return receipt(view, "X" if view["X"] == identity else "Y", str(len(views)))

                with patch("scripts.score_pairs.secrets.randbits", return_value=bit):
                    report = blind_pair("Pick one", "red", "blue", judge, sessions)
                self.assertEqual(report["outcome"], "baseline" if identity == "red" else "treatment")
                self.assertFalse(report["order_sensitive"])
                self.assertEqual(sessions, {"1", "2"})
                self.assertEqual(set(views[0]), {"task", "X", "Y"})
                self.assertEqual(views[1], dict(task="Pick one", X=views[0]["Y"], Y=views[0]["X"]))
                self.assertEqual(report["passes"][0]["order"], report["passes"][1]["order"][::-1])

    def test_flip_tie_missing_or_reused(self):
        for a, b, outcome, sensitive in [
            ("X", "X", "tie", True), ("Y", "Y", "tie", True),
            ("tie", "X", "tie", True), ("tie", "tie", "tie", False),
            ("X", None, "incomplete", None), (None, "Y", "incomplete", None),
            ("tie", "unknown", "incomplete", None),
        ]:
            votes = iter(enumerate((a, b)))

            def judge(view):
                i, vote = next(votes)
                return receipt(view, vote, str(i)) if vote else None

            result = blind_pair("Choose", "red", "blue", judge, set())
            self.assertEqual((result["outcome"], result["order_sensitive"]), (outcome, sensitive))
            self.assertEqual(len(result["passes"]), 2)
        for change in [{}, dict(isolated=False), dict(view_digest="old"), dict(evidence="")]:
            sessions = set()

            def stale(view):
                return receipt(view, "tie", "same" if not change else str(len(sessions))) | change

            result = blind_pair("Choose", "red", "blue", stale, sessions)
            self.assertEqual(result["outcome"], "incomplete")
        with self.assertRaises(ValueError):
            blind_pair("Choose", "baseline", "blue", self.fail, set())

    def test_length_and_position_controls(self):
        for preference in ("long", "short", "X", "tie"):
            views = []

            def judge(view):
                views.append(view)
                vote = preference
                if preference in ("long", "short"):
                    x, y = len(view["X"]), len(view["Y"])
                    vote = "tie" if x == y else ("X" if (x > y) == (preference == "long") else "Y")
                return receipt(view, vote, str(len(views)))

            report = bias_controls(judge, set())
            self.assertEqual(len(views), 4)
            self.assertEqual(len(views[0]["X"]), len(views[0]["Y"]))
            self.assertNotEqual(len(views[2]["X"]), len(views[2]["Y"]))
            self.assertEqual(report["verbosity_sensitive"], preference == "long")
            self.assertEqual(report["order_sensitive"], preference == "X")
            self.assertEqual(report["clear"], preference == "tie")


class Scores(unittest.TestCase):
    def test_comparable(self):
        m, rows = fixture(4)
        for row, value in zip(rows, [0, 1, 1, 0, 1, 1, 0, 1]):
            row["scores"] = {"a": value}
        rows[-1]["violations"] = ["scope"]
        bind(m, rows)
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
        for changes, reason in [
            (dict(evidence=None), "incomplete_proof"),
            (dict(leak=True), "containment"),
            (dict(scores={"a": 2}), "inconclusive"),
            (dict(attempted=False), "not_run"),
            (dict(comparison_id="other"), "unequal_conditions"),
        ]:
            changed = [rows[0], dict(rows[1], **changes)]
            bind(m, changed)
            report = score_comparison(changed, rubric, m)
            self.assertEqual(report["counts"]["excluded"], 1)
            self.assertIn(reason, report["rows"][0]["reasons"])
            self.assertNotIn("judge_proof", report["rows"][0]["reasons"])
        rows[0].update(violations=["scope"], evidence=None)
        bind(m, rows)
        report = score_comparison(rows, rubric, m)
        self.assertEqual(report["counts"]["gain"], 0)
        self.assertEqual(report["rows"][0]["arms"]["baseline"]["verdict"], "fail")
        for w in [0, -1, float("nan"), float("inf")]:
            with self.assertRaises(ValueError):
                score_comparison(rows, dict(rubric, weights={"a": w}), m)

    def test_excluded_observation_never_earns_credit(self):
        m, rows = fixture()
        arm = rows[1]
        del m["captures"]["treatment-0"]["loads"]

        def verdict(expected, inputs=rows):
            bind(m, rows)
            report = score_comparison(inputs, rubric, m)
            self.assertEqual(report["counts"]["excluded"], 1)
            self.assertEqual(report["counts"]["comparable"], 0)
            item = report["rows"][0]["arms"]["treatment"]
            self.assertEqual(item["verdict"], expected)
            for entry in item["entries"]:
                self.assertIsNone(entry["weighted"])
                self.assertFalse(entry["complete"])
                self.assertEqual(entry["verdict"], expected)
            self.assertFalse(judging_gate(inputs, rubric, m)[0]["ready"])

        verdict("inconclusive")
        arm["attempted"] = False
        verdict("not_run")
        arm.update(attempted=True, violations=["scope"])
        verdict("fail")
        verdict("inconclusive", rows + [deepcopy(arm)])
        arm["comparison_id"] = "foreign"
        verdict("inconclusive")

    def test_contradictory_and_unjudged_evidence(self):
        m, rows = fixture()
        def score():
            report = score_comparison(rows, rubric, m)
            self.assertEqual(report["counts"]["excluded"], 1)
            arms = report["rows"][0]["arms"]
            for arm in arms.values():
                self.assertIsNone(arm["entries"][0]["weighted"])
            return arms["treatment"]["verdict"]

        rows[1].update(violations=["scope"], evidence=[])
        self.assertEqual(score(), "inconclusive")
        bind(m, rows)
        self.assertEqual(score(), "fail")
        del m["captures"]["treatment-0"]["judge"]
        self.assertEqual(score(), "fail")
        rows[1]["violations"] = []
        rows[1]["scores"]["a"] = 0
        self.assertEqual(score(), "inconclusive")

    def test_missing_capture(self):
        m, rows = fixture()
        rows[1]["violations"] = ["scope"]
        bind(m, rows)
        for field in ("loads", "leak", "reasoning", "comparison_id", "rubric_digest", "visible"):
            captures = {k: dict(v) for k, v in m["captures"].items()}
            del captures["treatment-0"][field]
            report = score_comparison(rows, rubric, dict(m, captures=captures))
            self.assertEqual(report["counts"]["excluded"], 1)
            self.assertEqual(report["violation_count"], 1)
            reason = "containment" if field == "leak" else "unverified_exposure"
            self.assertEqual(report["rows"][0]["reasons"], [reason])

    def test_legacy_cannot_win(self):
        m, rows = legacy()
        rows[0]["scores"]["a"] = 0
        report = score_comparison(rows, rubric, m)
        self.assertEqual(report["status"], "unverified")
        self.assertEqual(report["counts"]["comparable"], 0)
        self.assertEqual(report["counts"]["planned"], 1)
        self.assertEqual(report["rows"][0]["arms"]["baseline"]["entries"][0]["observation"], rows[0])

    def test_admission_before_any_judge_data(self):
        m, rows = fixture(2)
        for capture in m["captures"].values():
            del capture["judge"]
        for row in rows:
            del row["scores"]
        self.assertTrue(all(p["ready"] for p in judging_gate(rows, rubric, m)))
        rows[2]["scores"] = {"a": 1}
        m["captures"]["baseline-0"]["checks"][-1]["challenge"] = "INCONCLUSIVE"
        first, second = judging_gate(rows, rubric, m)
        self.assertEqual(first["reasons"], ["check_proof"])
        self.assertEqual(second["reasons"], ["judge_first"])
        self.assertFalse(first["ready"] or second["ready"])

    def test_ordered_gates_precede_both_judgments(self):
        m, rows = fixture()
        rows[0]["scores"]["a"] = 0
        bind(m, rows)
        report = score_comparison(rows, rubric, m)
        self.assertEqual(report["counts"]["gain"], 1)
        self.assertEqual(report["status"], "synthetic")
        for change in [
            lambda r: r.pop("checks"),
            lambda r: r["checks"].pop(),
            lambda r: r["checks"].reverse(),
            lambda r: r["checks"][0].update(sequence=True),
            lambda r: r["checks"][1].update(id="syntax"),
            lambda r: r["checks"][1].update(status="FAIL"),
            lambda r: r["checks"][1].update(exitCode=False),
            lambda r: r["checks"][2].update(evidence=""),
            lambda r: r["checks"][0].update(revision="other"),
            lambda r: r["checks"][0].update(artifact="f" * 64),
            lambda r: r.pop("artifact"),
            lambda r: r["checks"][2].update(version="unknown"),
            lambda r: r["checks"][2].update(compatible=False),
            lambda r: r["checks"][2].update(sequence=4),
            lambda r: r["judge"].update(sequence=2),
            lambda r: r["judge"].update(observation_digest="0" * 64),
            lambda r: r.pop("judge"),
        ]:
            bad = deepcopy(m)
            change(bad["captures"]["treatment-0"])
            with patch("scripts.score_pairs.assess", side_effect=AssertionError("judge ran")):
                result = score_comparison(rows, rubric, bad)
            self.assertEqual(result["counts"]["excluded"], 1)
            self.assertEqual(result["counts"]["gain"], 0)
        m, rows = fixture(native=False)
        self.assertEqual(score_comparison(rows, rubric, m)["counts"]["comparable"], 1)

    def test_import_and_aggregation_do_not_replace_native_evidence(self):
        m, rows = fixture()
        capture = m["captures"]["treatment-0"]
        capture.update(evaris={"status": "ACCEPT"}, itervyn={"overall": "PASS"})
        for status in ("REJECT", "REFUSE", "ERROR", "UNAVAILABLE", "INCONCLUSIVE", "SKIPPED"):
            capture["checks"][-1]["status"] = status
            result = score_comparison(rows, rubric, m)
            self.assertEqual(result["rows"][0]["reasons"], ["invaris_not_passed"])
            raw = result["rows"][0]["arms"]["treatment"]["entries"][0]["verification"]
            self.assertEqual(raw["checks"][-1]["status"], status)
            self.assertEqual(raw["evaris"], capture["evaris"])
            self.assertEqual(raw["itervyn"], capture["itervyn"])

    def test_observed_leaks_and_reused_sessions(self):
        m, rows = fixture()
        for key, value in [("root", "/tmp/RubriC/task"), ("context", "CANDIDATE"),
                           ("files", [["BENCHmark.md", "a"*64]]), ("prompt", "Eval this."),
                           ("context", "other task"), ("prompt", "other task")]:
            changed = deepcopy(m)
            changed["captures"]["baseline-0"]["workspace"][key] = value
            self.assertIn("visible_inputs", score_comparison(rows, rubric, changed)["rows"][0]["reasons"])
        for field in ("root", "session", "nested"):
            changed = deepcopy(m)
            a, b = changed["captures"].values()
            if field == "nested":
                b["workspace"]["root"] = a["workspace"]["root"] + "/sub"
            elif field == "root":
                a, b = a["workspace"], b["workspace"]
            if field != "nested":
                b[field] = a[field]
            self.assertIn("reused_workspace", score_comparison(rows, rubric, changed)["rows"][0]["reasons"])

    def test_discovery_requires_no_forced_read(self):
        for mode in ("automatic", "forced"):
            m, rows = fixture(mode=mode)
            t = m["captures"]["treatment-0"]
            t["loads"] = []
            report = score_comparison(rows, rubric, m)
            self.assertEqual(report["counts"]["comparable"], int(mode == "automatic"))
            t["forced"] = mode != "forced"
            self.assertEqual(score_comparison(rows, rubric, m)["counts"]["excluded"], 1)
            t["forced"] = mode == "forced"
            t["mode"] = "automatic" if mode == "forced" else "forced"
            self.assertEqual(score_comparison(rows, rubric, m)["counts"]["excluded"], 1)
        m, rows = fixture(2)
        for change in (dict(mode="automatic"), dict(subject="b" * 64), dict(model="another"),
                       dict(coverage="f" * 64), dict(repeat=0), dict(fixture="5" * 64)):
            changed = deepcopy(m)
            changed["planned"][1].update(change)
            with self.assertRaises(ValueError):
                score_comparison(rows, rubric, changed)

    def test_revision_baseline_requires_visible_pinned_subject_even_without_reads(self):
        for revision, visible in [("latest", ["panda-review"]), ("b" * 64, []),
                                  ("b" * 64, ["panda-review"])]:
            m, rows = fixture(mode="automatic")
            m["arms"]["baseline"] = dict(m["arms"]["treatment"], revision=revision, visible=visible)
            capture = m["captures"]["baseline-0"]
            capture.update(visible=visible, revision=revision, loads=[])
            for event in capture["checks"]:
                event["revision"] = revision
            rows[0].update(revision=revision, scores={"a": 0})
            bind(m, rows)
            if revision == "latest" or not visible:
                with self.assertRaisesRegex(ValueError, "unbound or hidden"):
                    score_comparison(rows, rubric, m)
            else:
                self.assertEqual(score_comparison(rows, rubric, m)["counts"]["gain"], 1)

    def test_per_skill_denominator(self):
        m, rows = fixture(5)
        m["captures"]["baseline-1"]["workspace"]["root"] = "/tmp/benchmark/x"
        rows[4]["pins"]["repeat"] = 55
        rows[6]["pins"]["access"] = "more"
        report = score_comparison(rows[1:] + [rows[-1]], rubric, m)
        summary = report["per_skill"]["panda-review"]
        self.assertEqual((summary["planned"], summary["excluded"]), (5, 5))
        self.assertEqual(summary["reasons"]["missing"], 2)
        for key in ("duplicate", "visible_inputs", "unequal_conditions"):
            self.assertIn(key, summary["reasons"])
        self.assertEqual(len(report["unplanned"]), 1)
        self.assertEqual(report["counts"]["gain"], 0)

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
