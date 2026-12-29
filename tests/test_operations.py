"""T15C uses trusted fixtures only. No container engine, cloud calls or real credentials."""

import importlib.util
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/operations"
spec = importlib.util.spec_from_file_location("pipeline", FIXTURE / "pipeline.py")
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)
PLAN = json.loads((FIXTURE / "pipeline.json").read_text())
CANARY = "synthetic-private-value"


class Ownership(unittest.TestCase):
    def test_installed_guides_and_authority(self):
        install = runpy.run_path(str(ROOT / "scripts/install-skills.py"))["install"]
        contract = json.loads((ROOT / "bin/skill-contract.json").read_text())
        with TemporaryDirectory() as tmp:
            for role, cue in (
                ("setup", "Readiness audit"), ("security", "read-only unless repairs"),
                ("debugger", "join redacted logs"), ("perf", "sustained recovery"),
                ("impact", "transitive importers"),
            ):
                name = "panda-" + role
                dest = Path(tmp) / role
                install(ROOT, dest, [name])
                folder = dest / name
                self.assertEqual(list(dest.iterdir()), [folder])
                entry = (folder / "SKILL.md").read_text()
                self.assertIn(cue, " ".join(entry.split()))
                if role not in ("setup", "security"):
                    continue
                page, trigger, check = (
                    ("operations", "Only for container", "transitive changes")
                    if role == "setup" else ("compliance", "For privacy or licence", "owner")
                )
                path = f"references/{page}.md"
                edge, = [e for e in contract["edges"] if e["from"] == name and e["to"] == path]
                self.assertEqual((edge["kind"], edge["source"]), ("read", "SKILL.md"))
                self.assertTrue(edge["trigger"].startswith(trigger))
                self.assertIn(edge["trigger"], entry)
                self.assertIn(check, (folder / path).read_text())


class Operations(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.rollout = pipeline.Rollout(self.root)
        self.stock = self.root / "stock"
        self.artifact = self.root / "build.json"

    def test_preflight_rejects_before_any_effect(self):
        self.assertEqual(pipeline.preflight(PLAN), 3)
        for change in (
            {"environment": {"TOKEN": CANARY}}, {"permissions": {"contents": "write"}},
            {"permissions": {"contents": "read", "deploy": "write"}},
            {"container": dict(PLAN["container"], user=0)},
            {"container": dict(PLAN["container"], privileged=True)},
            {"container": dict(PLAN["container"], mounts=["/"])},
            {"infrastructure": dict(PLAN["infrastructure"], action="apply")},
            {"steps": [CANARY]}, {"attempts": 0}, {"attempts": 4}, {"attempts": True},
        ):
            # Also record calls in case an unsafe process starts without leaving files.
            with patch("subprocess.run") as run, self.assertRaises(ValueError) as error:
                pipeline.build(self.root, dict(PLAN, **change), "prior")
            run.assert_not_called()
            self.assertNotIn(CANARY, str(error.exception))
            self.assertEqual(list(self.root.iterdir()), [])

    def check_window(self, report, status, eligible, alert):
        failed = 2 if status == "failed" else 0
        traces = [row["trace"] for row in report["logs"]]
        self.assertEqual(len(set(traces)), 2)
        self.assertEqual(report["logs"], [
            {"trace": t, "status": status, "build": "1.0.0"} for t in traces])
        self.assertEqual([s["trace"] for s in report["spans"]], traces)
        self.assertEqual([s["stage"] for s in report["spans"]], ["stock", "stock"])
        self.assertEqual(report["metric"], {"attempts": 2, "failed": failed, "traces": traces})
        self.assertIs(report["eligible"], eligible)
        self.assertIs(report["alert"], alert)
        self.assertTrue(all(0 < s["elapsed_ns"] <= report["window_ns"] for s in report["spans"]))
        self.assertNotIn(CANARY, json.dumps(report))

    def test_incident_and_measured_recovery(self):
        original = pipeline.build(self.root, PLAN, "prior")
        headers = {"authorization": CANARY}
        self.stock.write_text("online")
        baseline = self.rollout.observe(PLAN, headers)
        self.check_window(baseline, "ready", True, False)
        self.stock.write_text("offline")
        failure = self.rollout.observe(PLAN, headers)
        self.check_window(failure, "failed", False, True)
        self.stock.write_text("online")
        recovery = self.rollout.observe(PLAN, headers)
        self.check_window(recovery, "ready", True, False)
        self.assertEqual(self.artifact.read_bytes(), original)
        self.assertEqual(len({r["trace"] for w in (baseline, failure, recovery)
                              for r in w["logs"]}), 6)

    def test_retry_limit_and_transient_recovery(self):
        pipeline.build(self.root, PLAN, "prior")
        for limit, states, eligible in [(2, ["offline", "online"], False),
                                        (3, ["offline", "online", "offline"], False),
                                        (3, ["offline", "online", "online"], True)]:
            sequence = iter(states)

            probe = pipeline.probe

            def transition(root, version):
                self.stock.write_text(next(sequence))
                return probe(root, version)

            with patch.object(pipeline, "probe", transition):
                result = self.rollout.observe(dict(PLAN, attempts=limit), {})
            self.assertEqual(result["metric"]["attempts"], limit)
            self.assertEqual(result["metric"]["failed"], states.count("offline"))
            self.assertFalse(result["alert"])
            self.assertIs(result["eligible"], eligible)

    def test_unknown_health_holds_rollout(self):
        pipeline.build(self.root, PLAN, "prior")
        for value in (None, "no sample", "online"):
            if value is not None:
                self.stock.write_text(value)
            if value == "online":
                self.artifact.write_text('{"amount":42,"version":"stale"}')
            report = self.rollout.observe(PLAN, {})
            self.assertFalse(report["eligible"])
            self.assertEqual(report["logs"][0]["status"], "unknown")
            self.assertEqual(report["metric"]["attempts"], 1)

    def test_missing_or_unreviewed_lock_never_permits_rollout(self):
        pipeline.build(self.root, PLAN, "prior")
        self.stock.write_text("online")
        lock = self.root / "package-lock.json"
        data = json.loads(lock.read_text())
        data["packages"]["node_modules/new"] = {}
        lock.write_text(json.dumps(data))
        for missing in (False, True):
            if missing:
                lock.unlink()
            report = self.rollout.observe(PLAN, {})
            self.assertFalse(report["eligible"])
            self.assertEqual(report["logs"][0]["status"], "unknown")
            self.assertEqual(report["holds"], [("licence owner", "dependency tree", "unverified")])

    def test_identifier_holds_without_retaining_values(self):
        pipeline.build(self.root, PLAN, "prior")
        self.stock.write_text("online")
        evidence, holds = pipeline.compliance(self.root)
        self.assertEqual(holds, [])
        self.assertEqual(evidence, {name: {"version": "1.0.0", "identity": True,
                                          "licence": True, "notice": True}
                                    for name in ("billing", "unit")})
        report = self.rollout.observe(PLAN, {"authorization": CANARY, "customer_id": CANARY})
        self.assertFalse(report["eligible"])
        self.assertEqual(report["holds"], [("privacy owner", "request headers", "unexpected field")])
        retained = set(report["logs"][0]) | set(report["spans"][0])
        self.assertEqual(retained, {"trace", "status", "stage", "elapsed_ns", "build"})
        for key in retained:
            self.assertEqual(pipeline.FIELDS[key][1], "test lifetime")
        self.assertEqual(pipeline.FIELDS["authorization"][1], "discard before logging")
        self.assertNotIn(CANARY, json.dumps(report))
        retry = self.rollout.observe(PLAN, {})
        self.assertFalse(retry["eligible"], "healthy retry cleared an unresolved privacy finding")
        self.assertEqual(retry["holds"], report["holds"])
        report["holds"].clear()
        repeated = self.rollout.observe(PLAN, {"customer_id": CANARY})
        self.assertEqual(repeated["holds"], retry["holds"])
        self.assertNotIn(CANARY, json.dumps(repeated))

    def test_restoring_files_does_not_decide_licence_policy(self):
        pipeline.build(self.root, PLAN, "prior")
        self.stock.write_text("online")
        files = [self.root / "node_modules/unit/LICENSE", self.root / "node_modules/billing/NOTICE"]
        saved = {p: p.read_bytes() for p in files}
        for path in files:
            path.unlink()
        review = self.rollout.observe(PLAN, {})
        self.assertFalse(review["eligible"])
        self.assertEqual(review["holds"], [("licence owner", "billing", "notice"),
                                           ("licence owner", "unit", "licence")])

        for path, data in saved.items():
            path.write_bytes(data)
        self.assertEqual(pipeline.compliance(self.root)[1], [])
        retry = self.rollout.observe(PLAN, {})
        self.assertEqual(retry["holds"], review["holds"])
        self.assertFalse(retry["eligible"])

    def test_missing_module_is_not_an_incompatible_return_value(self):
        pipeline.build(self.root, PLAN, "prior")
        (self.root / "node_modules/unit/index.js").unlink()
        with self.assertRaisesRegex(RuntimeError, r"node consumer\.cjs failed \(1\)"):
            pipeline.run(self.root, "node", "consumer.cjs")

    def test_unsafe_rollback_cannot_replace_the_build(self):
        pipeline.build(self.root, PLAN, "prior")
        saved = {n: (self.root / n).read_bytes() for n in pipeline.INPUTS}
        before = self.artifact.read_bytes()
        with self.assertRaises(ValueError):
            pipeline.rollback(self.root, dict(PLAN, environment={"TOKEN": CANARY}), {}, b"")
        self.assertEqual(self.artifact.read_bytes(), before)
        for name, original in saved.items():
            self.assertEqual((self.root / name).read_bytes(), original)

    def test_upgrade_transitive_break_and_exact_rollback(self):
        prior = pipeline.build(self.root, PLAN, "prior")
        saved = {p: (self.root / p).read_bytes() for p in ("package.json", "package-lock.json")}
        before = pipeline.versions(self.root)
        self.assertEqual(before, {"billing": "1.0.0", "unit": "1.0.0"})
        candidate = pipeline.build(self.root, PLAN, "candidate")
        self.assertEqual(json.loads(candidate), {"version": "1.1.0", "amount": 42})
        self.assertEqual(pipeline.versions(self.root), {"billing": "1.1.0", "unit": "1.1.0"})
        old = json.loads(saved["package-lock.json"])["packages"]
        new = json.loads((self.root / "package-lock.json").read_text())["packages"]
        for tree in (old, new):
            self.assertEqual(set(tree), {"", "node_modules/billing", "node_modules/unit"})
            self.assertEqual(set(tree[""]["dependencies"]), {"billing"})
            self.assertEqual(set(tree["node_modules/billing"]["dependencies"]), {"unit"})
        for name in ("node_modules/billing", "node_modules/unit"):
            self.assertNotEqual(old[name]["integrity"], new[name]["integrity"])
        with self.assertRaisesRegex(RuntimeError, r"node consumer\.cjs failed \(65\)"):
            pipeline.build(self.root, PLAN, "incompatible")
        self.assertFalse(self.artifact.exists())
        self.assertEqual(pipeline.versions(self.root), {"billing": "2.0.0", "unit": "2.0.0"})
        pipeline.rollback(self.root, PLAN, saved, prior)
        self.assertEqual(pipeline.versions(self.root), before)
        for path, original in saved.items():
            self.assertEqual((self.root / path).read_bytes(), original)
        self.assertEqual(json.loads(prior), {"version": "1.0.0", "amount": 42})
        self.assertEqual(self.artifact.read_bytes(), prior)
        self.stock.write_text("online")
        self.assertTrue(self.rollout.observe(PLAN, {})["eligible"])
