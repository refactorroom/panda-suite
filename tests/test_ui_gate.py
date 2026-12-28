"""Exercise real Chrome surfaces, then test the host's Phase 4 replay boundary."""

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "skills/panda-design"
FIXTURE = ROOT / "tests/fixtures/ui-gate"
MATRIX = {f"{surface}-{width}-{locale}": "narrow" if width == 360 else "wide"
          for surface in ("react", "plain") for width in (360, 1280) for locale in ("de", "ar")}
STATES = ("hover", "focus", "button", "error", "submit", "loading", "success")


def fingerprint(items):
    return sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()


def observe(folder):
    modules = os.environ.get("PANDA_UI_MODULES", str(ROOT / ".panda-suite/ui-gate/node_modules"))
    output = subprocess.check_output(["node", str(FIXTURE / "probe.cjs"), str(folder)],
                                     env=dict(os.environ, NODE_PATH=modules), timeout=120)
    report = json.loads(output)
    contract = json.loads((DESIGN / "assets/contracts/example/ContactForm.json").read_text())
    if set(report["recovery"]) != set(MATRIX):
        raise ValueError("missing recovery surface")
    for case, row in report["recovery"].items():
        expected = dict(hover=0, focus=0, button=0, error=0, again=0,
                        submit=1, loading=1, rejected=1, retry=2, success=2)
        if row["failures"] or list(row["states"]) != list(expected):
            raise ValueError("recovery regression")
        for state, sends in expected.items():
            file = folder / f"{case}-recovery-{state}"
            png = file.with_suffix(".png").read_bytes()
            ax = file.with_suffix(".json").read_bytes()
            observation = json.loads(ax)
            if (observation["metrics"]["sends"] != sends or not observation["ax"]
                    or not png.startswith(b"\x89PNG\r\n\x1a\n")
                    or row["states"][state] != dict(rendered=sha256(png).hexdigest(),
                                                   accessibility=sha256(ax).hexdigest())):
                raise ValueError("invalid recovery capture")
    for case, row in report["cases"].items():
        if tuple(row["states"]) != STATES:
            raise ValueError("missing observed state")
        previous, counts = 0, {}
        for state, pins in row["states"].items():
            file = folder / f"{case}-{state}"
            png = file.with_suffix(".png").read_bytes()
            ax = file.with_suffix(".json").read_bytes()
            observation = json.loads(ax)
            sends = observation["metrics"]["sends"]
            counts["form." + state] = sends - previous
            previous = sends
            if not png.startswith(b"\x89PNG\r\n\x1a\n") or not observation["ax"]:
                raise ValueError("empty capture")
            if pins != dict(rendered=sha256(png).hexdigest(), accessibility=sha256(ax).hexdigest()):
                raise ValueError("capture digest mismatch")
        for spec in contract["states"].values():
            if "test" in spec and counts[spec["test"]] != spec["events"]:
                raise ValueError(f"{case} {spec['test']} callback count mismatch")
        if counts["form.button"] != 0:
            raise ValueError("Tab to submit must not send")
    return report


def review_for(report, target):
    """Model independent host observations and specialist verdicts. No actual dispatch."""
    cases = {}
    for case, size in MATRIX.items():
        observed = report["cases"][case]
        cases[case] = dict(size=size, status="FAIL" if observed["failures"] else "PASS")
        for kind in ("rendered", "accessibility"):
            cases[case][kind] = fingerprint({k: v[kind] for k, v in observed["states"].items()})
    roles = ["panda-design", "panda-test", "panda-review"]
    checks = {name: dict(status="PASS", target=target.copy(), ref=name) for name in roles}
    for name, kind in [("panda-design", "rendered"), ("panda-test", "accessibility")]:
        checks[name].update(engine=report["browser"], captures={k: v[kind] for k, v in cases.items()})
    return dict(target=target.copy(), ui=True, matrix=MATRIX.copy(),
                health=dict.fromkeys(["panda-craft", *roles], "healthy"), checks=checks,
                triggers=dict(security=False, perf=False, skills=False),
                browser=dict(available=True, target=target | {"artifact": report["artifact"]},
                             engine=report["browser"], cases=cases))


class BrowserReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            cls.report = observe(Path(tmp))

    def setUp(self):
        self.api = runpy.run_path(str(ROOT / "skills/panda-lead/scripts/playbooks.py"))
        self.args = ("panda-lead", "Feature", "form@base")
        pin = self.api["select"](*self.args)
        self.binding = (self.args[2], self.args[1], pin["sha256"])
        self.events, self.checked = [pin], {}
        for i, label in enumerate(pin["checkpoints"], 1):
            ref = "panda-review" if label == "Review impact" else f"check-{i}"
            self.events.append(dict(step=i, evidence=ref))
            self.checked[(*self.binding, label)] = ref
        # Earlier checkpoints exercise cursor ordering only. Browser evidence is measured.
        model = runpy.run_path(str(ROOT / "tests/fixtures/runtime-proof/records.py"))
        runtime = model["synthetic"](pin, [e["evidence"] for e in self.events[1:5]])
        self.checked[(*self.binding, "runtime", "records")] = runtime
        for row in [runtime["target"], *runtime["records"][2:]]:
            row["artifact"] = self.report["artifact"]
        self.review = review_for(self.report, runtime["target"])

    def cursor(self, review, **kwargs):
        checked = self.checked | {(*self.binding, "craft", "review"): review}
        options = dict(edit_authorized=True, craft_required=True, craft_selected=True, ui=True)
        result = self.api["replay"](*self.args, self.events, verified=checked, **(options | kwargs))
        if result["cursor"]:
            self.assertEqual(result["tasks"][4]["status"], "paused")
            self.assertEqual(result["tasks"][5]["status"], "pending")
        return result["cursor"]

    def test_faults_are_independent_and_replayed_on_both_surfaces(self):
        for case in MATRIX:
            self.assertEqual(self.report["cases"][case]["failures"], [], case)
        for surface in ("react", "plain"):
            case = surface + "-360-de"
            for fault, restored in (("focus", "-repaired"), ("overflow", "")):
                bad = self.report["cases"][case + "-" + fault]
                self.assertEqual(bad["failures"], [fault])
                self.assertEqual(self.report["cases"][case + restored]["failures"], [])
                changed = deepcopy(self.report)
                changed["cases"][case] = bad
                self.assertEqual(self.cursor(review_for(changed, self.review["target"])), 5)
                self.assertIsNone(self.cursor(self.review))

    def test_ui_only_and_overlapping_triggers_are_cumulative(self):
        r = self.review
        self.assertIsNone(self.cursor(r))
        self.assertEqual(self.cursor(r, craft_selected=False), 5)
        self.assertEqual(self.cursor(r, ui=None), 5)
        self.assertEqual(self.cursor(r, ui=False, non_ui_reason="Only indexes changed"), 5)
        self.assertEqual(self.cursor(r | {"triggers": {}}), 5)
        r["triggers"]["security"] = None
        self.assertEqual(self.cursor(r), 5)
        r["triggers"].update(security=True, perf=True)
        for name in ("panda-security", "panda-perf", "panda-invaris"):
            self.assertEqual(self.cursor(r), 5)
            r["health"][name] = "healthy"
            r["checks"][name] = dict(status="PASS", ref=name, target=r["target"].copy())
            if name == "panda-perf":
                self.assertIsNone(self.cursor(r))
                r["triggers"]["skills"] = True
        self.assertIsNone(self.cursor(r))
        for name in r["checks"]:
            with self.subTest(role=name):
                bad = deepcopy(r)
                bad["checks"][name]["status"] = "FAIL"
                self.assertEqual(self.cursor(bad), 5)
                bad["checks"][name]["status"] = "PASS"
                bad["checks"][name]["target"]["diff"] = "0" * 64
                self.assertEqual(self.cursor(bad), 5)

    def test_current_proof_cannot_survive_missing_or_substituted_evidence(self):
        self.assertIsNone(self.cursor(self.review))
        case = "plain-360-ar"
        for path, value in [
            ("health.panda-design", "missing"), ("health.panda-test", "unhealthy"),
            ("health.panda-craft", "unknown"), ("checks.panda-review.ref", "old-review"),
            ("checks.panda-test", None), ("checks.panda-design.captures", {}),
            ("matrix", {case: "narrow"}), ("browser", None), ("browser.available", False),
            ("browser.cases", {}), ("browser.target.revision", "other"),
            ("target.artifact", "0" * 64), ("browser.cases." + case + ".rendered", "e" * 64),
            ("browser.cases." + case + ".accessibility", ""), ("browser.cases." + case + ".size", "wide"),
            ("checks.panda-test.engine", "other"), ("checks.panda-test.captures." + case, "a" * 64),
        ]:
            with self.subTest(path=path):
                bad = deepcopy(self.review)
                node = bad
                *parents, key = path.split(".")
                for k in parents:
                    node = node[k]
                node[key] = value
                self.assertEqual(self.cursor(bad), 5)
        wrong_build = self.report | {"artifact": "d" * 64}
        self.assertEqual(self.cursor(review_for(wrong_build, self.review["target"])), 5)
        stale = review_for(self.report, self.review["target"] | {"diff": "a" * 64})
        self.assertEqual(self.cursor(stale), 5)
        self.assertIsNone(self.cursor(self.review))

    def test_backend_exclusion_is_recorded_and_other_checks_remain(self):
        r = self.review
        r.update(ui=False, exclusion="Server index change only")
        del r["browser"], r["matrix"]
        for role in ("panda-design", "panda-test"):
            del r["health"][role], r["checks"][role]
        for reason in (None, "no UI", "Another explanation"):
            self.assertEqual(self.cursor(r, ui=False, non_ui_reason=reason), 5)
        self.assertIsNone(self.cursor(r, ui=False, non_ui_reason=r["exclusion"]))
        r["triggers"]["perf"] = True
        self.assertEqual(self.cursor(r, ui=False, non_ui_reason=r["exclusion"]), 5)


class FormContract(unittest.TestCase):
    def test_opt_in_form_and_default_table_remain_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "example"
            shutil.copytree(DESIGN / "assets/contracts/example", folder)
            path = folder / "contract.json"
            command = ["node", str(DESIGN / "scripts/harness.mjs"), "check", "--contract", str(path)]
            default = json.loads(subprocess.check_output(command))
            self.assertEqual(default["digest"], json.loads((folder / "evidence.json").read_text())["digest"])
            self.assertFalse(any(c["subject"] == "ContactForm" for c in default["criteria"]))
            contract = json.loads(path.read_text())
            contract["components"].append("ContactForm.json")
            path.write_text(json.dumps(contract))
            form = json.loads(subprocess.check_output(command))
            self.assertNotEqual(form["digest"], default["digest"])
            self.assertTrue(any(c["subject"] == "ContactForm" for c in form["criteria"]))
            states = json.loads((folder / "ContactForm.json").read_text())["states"]
            self.assertEqual({s["test"] for s in states.values() if "test" in s},
                             {"form." + name for name in STATES if name != "button"})

    def test_direct_design_preserves_active_protocols(self):
        entry = (DESIGN / "SKILL.md").read_text()
        self.assertIn("disable-model-invocation: false", entry)
        for phrase in ("Never start a protocol", "PANDA-ADLC", "PANDA-LOOP", "any rendered HTML",
                       "references/components/form.md", "references/components/table.md"):
            self.assertIn(phrase, entry)
        craft = ROOT / "skills/panda-craft"
        self.assertIn("disable-model-invocation: true", (craft / "SKILL.md").read_text())
        policy = (craft / "references/adlc.md").read_text()
        for term in ("panda-design", "panda-test", "static-only", "overlapping triggers"):
            self.assertIn(term, policy)
