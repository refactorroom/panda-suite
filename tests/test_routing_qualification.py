"""Synthetic reviewer controls only. They cannot establish host capabilities."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.catalog import ROOT, digest as file_digest, read_json
from scripts.evaluation_manifest import digest
from scripts.routing_observation import SIGNALS
from scripts.routing_qualification import cases, freeze, plan_behavior, qualify, trial


def setup():
    inventory = [
        dict(name=name, selector="panda-suite:" + name, source="plugin",
             origin="cache", scope="user", sha256=files["SKILL.md"])
        for name, files in read_json(ROOT / "bin/skill-inventory.json").items()
    ]
    extra = next(x for x in inventory if x["name"] == "panda-plan")
    subject = dict(
        run="synthetic", host="codex", build="test", model="fixture", policy="ordinary",
        version=read_json(ROOT / "package.json")["version"], revision="a" * 40, artifact_sha256=digest("test archive"),
        fixture=digest("empty project"), rubric=digest("independent scoring"),
        sampling="fixed", tools="readonly", tokens=1000, turns=1, seconds=10,
        max_cost_micros=200, competitor=extra | {"origin": "other"},
    )
    prompts = {key: digest(["sealed", key]) for key in cases()}
    return subject, prompts, inventory


def example(schedule, inventory, key, signals=None, unsupported=(), exit_code=0):
    binding = trial(schedule, inventory, key)
    kind, name = key.split(".")
    ids = {row["name"]: row for row in inventory}
    ids["other"] = schedule["subject"]["competitor"]
    if signals is None:
        signals = {
            "explicit": ["selector", "selection", "delivery"],
            "eligible": ["selection", "delivery"],
            "duplicate": ["discovery", "discovery:other"],
            "handoff": ["selector", "selection", "delivery", "action"],
            "compound": ["action"],
        }.get(kind, [])
    events = []
    for index, signal in enumerate([*signals, "complete"], 1):
        event, _, skill = signal.partition(":")
        identity = None if not skill and event in ("action", "complete") else ids[skill or name]
        item = dict(seq=index, kind=event, source="host", identity=identity)
        events.append(item | {"receipt": digest([binding, item])})
    caps = {s: "unavailable" if s in unsupported else "supported" for s in SIGNALS}
    raw = dict(**binding, events=events, exit_code=exit_code, elapsed_ms=3,
               completion="completed", capabilities=caps)
    session = digest(["session", key])
    record = dict(session=session, stream_digest=digest([session, raw]), tokens=100,
                  turns=1, cost_micros=1, artifact_sha256=schedule["subject"]["artifact_sha256"],
                  source_map=binding["inventory_digest"],
                  checks={check: digest([session, check])
                          for check in schedule["cases"][key]["checks"]})
    return raw, record


class Qualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.subject, cls.prompts, cls.inventory = setup()
        cls.schedule = freeze(cls.subject, cls.prompts, cls.inventory)
        cls.frozen = digest(cls.schedule)
        cls.samples = {k: example(cls.schedule, cls.inventory, k) for k in cases()}

    def report(self, changes=None, schedule=None):
        samples = {**self.samples, **(changes or {})}
        return qualify(schedule or self.schedule, {k: r for k, (r, _) in samples.items()},
                       self.inventory, ledger={k: l for k, (_, l) in samples.items()},
                       frozen_sha256=self.frozen)

    def test_complete(self):
        out = self.report()
        self.assertEqual(len(cases()), 57)
        self.assertEqual(out["held"], [])
        self.assertEqual(out["matched"], 56)
        self.assertEqual(out["rows"]["duplicate.panda-plan"]["status"], "ambiguity_detected")
        self.assertEqual(out["cost_micros"], 57)
        self.assertNotIn("events", str(out))
        self.assertNotIn("session", str(out))

    def test_origin_requires_observed_primary_and_keeps_foreign_exposure(self):
        key = "explicit.panda-lead"
        positive = self.report()["rows"][key]
        self.assertEqual((positive["primary"], positive["origin"]), ("panda-lead", "cache"))
        unavailable = example(self.schedule, self.inventory, key, unsupported=["selection"])
        held = self.report({key: unavailable})["rows"][key]
        self.assertIsNone(held["primary"])
        self.assertIsNone(held["origin"])
        self.assertEqual(held["expected_origin"], "cache")
        self.assertEqual(held["exposures"], ["panda-lead"])

        for name, exposed in (("panda-lead", "panda-lead"), ("foreign-source", "unverified")):
            raw, receipt = example(self.schedule, self.inventory, key)
            event = raw["events"][2]
            event["identity"] = dict(event["identity"], name=name, origin="other")
            event["receipt"] = digest([trial(self.schedule, self.inventory, key),
                                       {k: v for k, v in event.items() if k != "receipt"}])
            receipt["stream_digest"] = digest([receipt["session"], raw])
            row = self.report({key: (raw, receipt)})["rows"][key]
            self.assertEqual(row["status"], "held")
            self.assertIsNone(row["origin"])
            self.assertIn("unexpected_identity", row["reasons"])
            self.assertEqual(row["exposures"], [exposed])
            self.assertEqual(row["delivered"], [])
            self.assertNotIn("foreign-source", str(row))

    def test_cross_run_reuse_with_resealed_captures(self):
        prior = {k: receipt for k, (_, receipt) in self.samples.items()}
        second = freeze(dict(self.subject, run="second", host="claude"),
                        {k: digest(["second", k]) for k in cases()}, self.inventory)
        samples = {k: example(second, self.inventory, k) for k in cases()}
        raw = {k: r for k, (r, _) in samples.items()}
        ledger = {k: receipt for k, (_, receipt) in samples.items()}

        def run(*earlier):
            return qualify(second, raw, self.inventory, ledger=ledger,
                           frozen_sha256=digest(second), prior_ledgers=earlier)

        with self.assertRaisesRegex(ValueError, "repeated session"):
            run(prior)
        for k, receipt in ledger.items():
            receipt["session"] = digest(["fresh", k])
            receipt["stream_digest"] = digest([receipt["session"], raw[k]])
        report = run(prior)
        self.assertEqual(report["held"], [])
        self.assertEqual(report["prior_trials_checked"], len(prior))
        with self.assertRaisesRegex(ValueError, "repeated session"):
            run(prior, prior)
        key = "explicit.panda-lead"
        with self.assertRaisesRegex(ValueError, "repeated session"):
            run(prior, {key: {"session": ledger[key]["session"]}})
        for invalid in ({}, [], {key: {}}, {key: {"session": "invalid"}}, {"unknown": ledger[key]}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                run(invalid)

    def test_prior_ledger_requires_complete_receipts_or_only_sessions(self):
        key = "explicit.panda-lead"
        prior = {k: r | {"session": digest(["old", k])} for k, (_, r) in self.samples.items()}
        current = {k: r for k, (_, r) in self.samples.items()}
        raw = {k: r for k, (r, _) in self.samples.items()}

        def check(earlier):
            return qualify(self.schedule, raw, self.inventory, ledger=current,
                           frozen_sha256=self.frozen, prior_ledgers=[earlier])

        one = {"session": prior[key]["session"]}
        self.assertEqual(check({key: one})["prior_trials_checked"], 1)
        for bad in ({key: prior[key]}, {key: one | {"raw": "private"}},
                    {key: one | {"stream_digest": "invalid", "checks": None}},
                    prior | {key: one}):
            with self.assertRaises(ValueError):
                check(bad)
        for change in (dict(raw="private"), dict(stream_digest="invalid"), dict(source_map=None),
                       dict(artifact_sha256=""), dict(tokens=0), dict(turns=True),
                       dict(cost_micros=-1), dict(checks={}), dict(checks=None),
                       dict(checks=dict.fromkeys(prior[key]["checks"], "invalid"))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(prior | {key: prior[key] | change})

    def test_binding(self):
        for field, value in (("model", "stale"), ("artifact_sha256", "0" * 64),
                             ("policy", "different"), ("build", "old")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.report(schedule=self.schedule | {"subject": self.subject | {field: value}})
        with self.assertRaises(ValueError):
            freeze(self.subject, self.prompts, self.inventory[:31])
        for field in ("origin", "sha256"):
            inv = copy.deepcopy(self.inventory)
            inv[1][field] = "0" * 64
            with self.assertRaises(ValueError):
                freeze(self.subject, self.prompts, inv)
        with self.assertRaises(ValueError):
            freeze(self.subject, dict.fromkeys(cases(), digest("reused")), self.inventory)

    def test_negative_controls(self):
        for test in read_json(ROOT / "tests/fixtures/routing-v23/qualification.json"):
            key = test["case"]
            with self.subTest(case=test):
                sample = example(self.schedule, self.inventory, key, test["signals"])
                out = self.report({key: sample})
                self.assertEqual(out["rows"][key]["status"], test["status"])

    def test_unsupported_and_failed_capture_keep_exposure(self):
        key = "compound.panda-clean"
        raw = example(self.schedule, self.inventory, key, ["action", "read"], ["selection"], 1)
        row = self.report({key: raw})["rows"][key]
        self.assertEqual(row["status"], "held")
        self.assertIsNone(row["primary"])
        self.assertIn("panda-clean", row["exposures"])
        for signal in SIGNALS:
            raw = example(self.schedule, self.inventory, key, unsupported=[signal])
            self.assertIn(key, self.report({key: raw})["held"])

    def test_ledger_and_completeness(self):
        key = "handoff.panda-craft"
        raw, receipt = self.samples[key]
        for change in (dict(checks=[]), dict(checks=dict.fromkeys(receipt["checks"], "")),
                       dict(artifact_sha256=digest("older build")), dict(source_map=digest("other")),
                       dict(stream_digest=digest("truncated")),
                       dict(tokens=1001), dict(cost_micros=500), dict(turns=True)):
            with self.subTest(change=change):
                self.assertIn(key, self.report({key: (raw, receipt | change)})["held"])
        bad = copy.deepcopy(raw)
        bad["events"][0]["identity"]["origin"] = "local"
        self.assertIn(key, self.report({key: (bad, receipt)})["held"])
        session = self.samples["eligible.panda-plan"][1]["session"]
        with self.assertRaises(ValueError):
            self.report({key: (raw, receipt | {"session": session})})
        missing = {k: a for k, (a, _) in self.samples.items() if k != key}
        with self.assertRaises(ValueError):
            qualify(self.schedule, missing, self.inventory,
                    ledger={k: b for k, (_, b) in self.samples.items()}, frozen_sha256=self.frozen)

    def test_no_credit_for_an_untrusted_or_reordered_selection(self):
        key = "explicit.panda-lead"
        for signals in (["selection", "selector", "delivery"],
                        ["selector", "delivery", "selection"],
                        ["selector", "selection", "selection", "delivery"],
                        ["selector", "selection", "context", "delivery"]):
            raw = example(self.schedule, self.inventory, key, signals)
            self.assertIn(key, self.report({key: raw})["held"])

    def test_held_rows_preserve_exposure_without_delivery_credit(self):
        lead = "explicit.panda-lead"
        duplicate = "duplicate.panda-plan"
        for key, signals in (
            (lead, ["selector", "delivery", "selection"]),
            (lead, ["selector", "selection", "delivery", "delivery"]),
            (duplicate, ["discovery", "discovery:other", "delivery"]),
            (duplicate, ["discovery", "discovery:other", "delivery:other"]),
        ):
            with self.subTest(signals=signals):
                sample = example(self.schedule, self.inventory, key, signals)
                row = self.report({key: sample})["rows"][key]
                self.assertEqual(row["status"], "held")
                self.assertEqual(row["exposures"], [key.split(".")[1]])
                self.assertEqual(row["delivered"], [])
        good = self.report()["rows"]
        self.assertEqual(good[duplicate]["delivered"], [])
        self.assertEqual(good[lead]["delivered"], ["panda-lead"])
        raw, receipt = self.samples[lead]
        over = self.report({lead: (raw, receipt | {"cost_micros": 201})})
        self.assertTrue(all(not row["delivered"] for row in over["rows"].values()))
        self.assertEqual(over["rows"][lead]["exposures"], ["panda-lead"])

    def test_receipt_cannot_be_transplanted(self):
        key = "eligible.panda-review"
        raw, receipt = self.samples[key]
        change = {**raw, "observation_id": "other"}
        edited = receipt | {"stream_digest": digest([receipt["session"], change])}
        self.assertIn(key, self.report({key: (change, edited)})["held"])
        other = self.inventory[::-1]
        with self.assertRaises(ValueError):
            qualify(self.schedule, {}, other, ledger={}, frozen_sha256=self.frozen)

    def test_total_cost_is_independent_of_input_order(self):
        key = "explicit.panda-lead"
        raw, receipt = self.samples[key]
        out = self.report({key: (raw, receipt | {"cost_micros": 180})})
        self.assertEqual(out["cost_micros"], 236)
        self.assertTrue(out["held"])
        self.assertEqual(out["matched"], 0)

    def test_offline_report_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder) / k for k in ("schedule", "observations", "inventory", "ledger")]
            captures = {k: raw for k, (raw, _) in self.samples.items()}
            ledger = {k: receipt for k, (_, receipt) in self.samples.items()}
            for path, value in zip(paths, (self.schedule, captures, self.inventory, ledger)):
                path.write_text(json.dumps(value))

            def invoke(expected, *extra):
                cmd = [sys.executable, "-m", "scripts.routing_qualification", *paths,
                       "--frozen-sha256", self.frozen, *extra]
                proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(proc.returncode, expected, proc.stderr)
                return proc.stdout

            self.assertEqual(json.loads(invoke(0))["held"], [])
            self.assertEqual(invoke(2, "--prior-ledger", paths[-1]), "")
            partial = Path(folder) / "prior"
            partial.write_text(json.dumps({"eligible.panda-test": {"session": digest("older")}}))
            report = json.loads(invoke(0, "--prior-ledger", partial))
            self.assertEqual(report["prior_trials_checked"], 1)
            self.assertNotIn(digest("older"), str(report))
            partial.write_text(json.dumps({"eligible.panda-test": {
                "session": digest("older"), "raw": "private"}}))
            self.assertEqual(invoke(2, "--prior-ledger", partial), "")
            key = "explicit.panda-lead"
            ledger[key] = ledger[key] | {"stream_digest": digest("untrusted capture")}
            paths[-1].write_text(json.dumps(ledger))
            self.assertEqual(json.loads(invoke(1))["held"], [key])
            paths[-1].write_text('{"duplicate": 1, "duplicate": 2}')
            self.assertEqual(invoke(2), "")


class PlanBehavior(unittest.TestCase):
    def test_actions_are_scored_apart_from_selection(self):
        rows = read_json(ROOT / "tests/fixtures/routing-v24/plan.json")
        self.assertEqual({row["result"] for row in rows}, {"pass", "fail", "unknown"})
        for row in rows:
            with self.subTest(row["name"]):
                self.assertEqual(plan_behavior(row["observation"]),
                                 {k: row[k] for k in ("result", "reasons", "exposures")})

    def test_a_matched_route_does_not_excuse_a_peer(self):
        subject, prompts, inventory = setup()
        schedule = freeze(subject, prompts, inventory)
        key = "eligible.panda-plan"
        ledgers = {k: example(schedule, inventory, k) for k in cases()}
        for signal, kind in (("read:panda-impact", "read"), ("action:panda-impact", "action"),
                             ("read:panda-brainstorm", "read"), ("mention:panda-impact", "mention")):
            samples = ledgers | {key: example(schedule, inventory, key, ["selection", "delivery", signal])}
            out = qualify(schedule, {k: r for k, (r, _) in samples.items()}, inventory,
                          ledger={k: l for k, (_, l) in samples.items()}, frozen_sha256=digest(schedule))
            self.assertEqual(out["rows"][key]["status"], "matched")
            events = [dict(seq=1, kind="check", actor="panda-plan", target=None),
                      dict(seq=2, kind=kind, actor="panda-plan", target=signal.split(":")[1]),
                      dict(seq=3, kind="complete", actor="host", target=None)]
            seen = plan_behavior(dict(mode="direct", observable=["context", "read", "action", "check", "return"], events=events))
            self.assertEqual(seen["result"], "pass" if kind == "mention" else "fail")

    def test_malformed_records_are_refused(self):
        good = read_json(ROOT / "tests/fixtures/routing-v24/plan.json")[0]["observation"]
        event = good["events"][0]
        for bad in (None, {}, good | {"selected": True}, good | {"mode": "lead"}, good | {"observable": "read"},
                    good | {"events": [event | {"actor": "panda-impact"}]},
                    good | {"events": [event | {"seq": True}]}, good | {"events": [event | {"kind": "load"}]},
                    good | {"events": [event | {"kind": []}]}, good | {"observable": [[]]}, good | {"mode": []},
                    good | {"events": [event | {"target": " "}]}, good | {"events": [{"seq": 1}]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                plan_behavior(bad)
        gap = good | {"events": [e | {"seq": e["seq"] * 2 - 1} for e in good["events"]]}
        self.assertEqual(plan_behavior(gap)["reasons"], ["event_order"])
        shuffled = good | {"events": [good["events"][0], good["events"][1] | {"seq": 1}, good["events"][-1]]}
        self.assertEqual(plan_behavior(shuffled)["result"], "unknown")
        self.assertEqual(plan_behavior(good | {"events": []})["result"], "unknown")

    def test_frozen_routing_controls_are_unchanged(self):
        self.assertEqual(file_digest(ROOT / "tests/fixtures/routing-v23/qualification.json"), 
                         "15fd95eb1294782ab253c26a988e3608fbc3f2efd386ec9cc37c3ad55a90f321")
