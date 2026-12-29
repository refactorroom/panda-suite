"""Real disposable CLI pairs and independent negative controls for Lead."""

from copy import deepcopy
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/runtime-proof"
EXERCISE = runpy.run_path(str(FIXTURE / "exercise.py"))
MEASURED = runpy.run_path(str(FIXTURE / "records.py"))["measured"]
LEAD = "panda-lead"


def outcome(code, output, state="seed\n", error=""):
    return dict(exit=code, output=output, state=state, error=error)


SAVED = outcome(0, "accepted Ada\nsaved Ada\n", "seed\nAda\n")
INVALID = outcome(2, "invalid name\n")
EMITTED = outcome(0, "requested\n", "emitted")
CONTRACT = {
    "Bug Fix": ([outcome(2, "duplicate --name\n")], SAVED,
                "The parser accepts the second singleton and overwrites the first value"),
    "Feature": ([EMITTED], outcome(1, "", "absent", "Review the current preview before writing\n"),
                "Discovery returns without invoking the generator"),
    "Refactoring": ([SAVED, INVALID], outcome(2, "missing value\n"),
                    "The name lookup parses the arguments again"),
}


class RuntimeProof(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        install = runpy.run_path(str(ROOT / "scripts/install-skills.py"))["install"]
        dest = Path(tmp.name)
        for skill in (LEAD, "panda-verify-bootstrap", "panda-execute", "panda-refactor",
                      "panda-debugger", "panda-test"):
            install(ROOT, dest / skill, [skill])
        cls.dest = dest
        cls.api = runpy.run_path(str(dest / LEAD / LEAD / "scripts/playbooks.py"))
        bootstrap = dest / "panda-verify-bootstrap/panda-verify-bootstrap/scripts"
        cls.pairs = {title: EXERCISE["exercise"](title, bootstrap) for title in CONTRACT}

    def evidence(self, title):
        pair = self.pairs[title]
        args = LEAD, title, "task@" + pair["before"]
        pin = self.api["select"](*args)
        proof = MEASURED(pin, pair, *CONTRACT[title], EXERCISE["sha"])
        binding = (args[2], title, pin["sha256"])
        events = [pin]
        verified = {(*binding, "runtime", "records"): proof}
        for step, label in enumerate(pin["checkpoints"], 1):
            pointer = proof["records"][step-1]["ref"] if step <= 4 else f"review-{step}"
            events.append(dict(step=step, evidence=pointer))
            verified[(*binding, label)] = pointer

        def replay():
            return self.api["replay"](*args, events, verified=verified,
                                      edit_authorized=True, craft_required=False)
        return proof, replay

    def test_installed_methods_require_runtime_evidence_in_standalone_mode(self):
        for name, path in (("lead", "references/playbooks.md"), ("execute", "references/verification.md"),
                           ("refactor", "SKILL.md"), ("test", "SKILL.md"), ("debugger", "SKILL.md")):
            skill = "panda-" + name
            folder = self.dest / skill / skill
            entry = (folder / "SKILL.md").read_text()
            if path != "SKILL.md":
                self.assertIn(path, entry)
            guide = " ".join((folder / path).read_text().lower().split())
            for term in ("real surface", "fixture digest", "trace", "artifact", "revision",
                         "regression", "inconclusive"):
                with self.subTest(skill=skill, term=term):
                    self.assertIn(term, guide)

    def test_duplicate_rejected_before_write(self):
        pair = self.pairs["Bug Fix"]
        prior, = pair["baseline"]
        self.assertEqual(prior["actual"], outcome(0, "accepted Bea\nsaved Bea\n", "seed\nBea\n"))
        self.assertEqual(prior["trace"][:3], ["parse", "accept --name=Ada", "accept --name=Bea"])
        self.assertEqual(pair["replay"][0]["trace"], ["parse", "accept --name=Ada"])
        self.assertEqual(pair["replay"][0]["actual"], CONTRACT["Bug Fix"][0][0])
        self.assertEqual(pair["regression"]["actual"], SAVED)
        self.assertIn("+        if key in values:", pair["patch"])

    def test_discovery_emits_an_exercised_verifier_only_with_approval(self):
        pair = self.pairs["Feature"]
        prior, = pair["baseline"]
        self.assertEqual(prior["actual"], outcome(0, "requested\n", "absent"))
        self.assertEqual(prior["trace"], ["discovered cli.cjs"])
        self.assertIn("+generate()", pair["patch"])
        current, = pair["replay"]
        self.assertEqual(current["actual"], EMITTED)
        self.assertEqual(current["trace"], ["discovered cli.cjs", "preview", "emitted"])
        action = current["action"]
        self.assertEqual(action["record"], dict(id="add", probe="ledger 1", output="added 1",
                                               observed=True, state={"entries": 1}))
        self.assertEqual(action["state"], {"entries": 1})
        self.assertEqual(action["exits"], [0, 0])
        self.assertEqual(pair["regression"]["actual"], CONTRACT["Feature"][1])
        self.assertIsNone(pair["regression"]["action"])

    def test_denied_request_rejects_unexpected_emission_before_reading_guide(self):
        # A broken generator leaves a directory. Even opening a runner would be premature.
        source = b'from pathlib import Path\nPath("trace").write_text("unexpected write")\n' \
                 b'Path(".agents/skills/verify-ledger").mkdir(parents=True)\n'
        bootstrap = self.dest / "panda-verify-bootstrap/panda-verify-bootstrap/scripts"
        with self.assertRaisesRegex(AssertionError, "unexpected verifier emission"):
            EXERCISE["run"]("request.py", source, ["verify", "--deny"], bootstrap)

    def test_preserve_success_and_failure_while_removing_second_parse(self):
        pair = self.pairs["Refactoring"]
        self.assertIn('+    name = options["--name"]', pair["patch"])
        for prior, current, expected in zip(pair["baseline"], pair["replay"], [SAVED, INVALID], strict=True):
            self.assertEqual(prior["actual"], expected)
            self.assertEqual(current["actual"], prior["actual"])
            self.assertEqual(prior["trace"].count("parse"), 2)
            self.assertEqual(current["trace"].count("parse"), 1)
        self.assertEqual(pair["regression"]["actual"], outcome(2, "missing value\n"))

    def test_real_pairs_pass_and_pointers_alone_cannot_complete(self):
        for title, pair in self.pairs.items():
            with self.subTest(title=title):
                proof, replay = self.evidence(title)
                self.assertIsNone(replay()["cursor"])
                self.assertEqual([row["input"] for row in pair["baseline"]],
                                 [row["input"] for row in pair["replay"]])
                proof.clear()
                self.assertEqual(replay()["cursor"], 1)

    def test_reject_reused_evidence_and_stale_build_even_when_replay_matches_patch(self):
        for title in CONTRACT:
            proof, replay = self.evidence(title)
            change, rerun = proof["records"][2:]
            change["revision"] = rerun["revision"] = "another"
            self.assertEqual(replay()["cursor"], 3)
            proof, replay = self.evidence(title)
            base, trace, _, rerun = proof["records"]
            rerun["regressions"] = rerun["cases"]
            self.assertEqual(replay()["cursor"], 4)
            trace["ref"] = base["ref"]
            self.assertEqual(replay()["cursor"], 2)
            base["cases"][0]["actual"] = base["cases"][0]["expected"]
            if title != "Refactoring":
                self.assertEqual(replay()["cursor"], 1)

    def test_reject_substitutes_and_reopen_the_first_unsupported_step(self):
        for title in CONTRACT:
            proof, replay = self.evidence(title)
            good = deepcopy(proof)
            changes = [
                (1, ("kind",), "compile"), (1, ("kind",), "lint"), (1, ("kind",), "mock"),
                (1, ("artifact",), "3"*64), (1, ("status",), "inconclusive"), (1, ("revision",), "stale"),
                (2, ("observed",), ""), (2, ("cause",), None), (2, ("previous",), "other"),
                (2, ("revision",), "stale"), (3, ("site",), "other"), (3, ("diff",), "0"*64),
                (3, ("base",), "stale"), (3, ("previous",), "other"),
                (4, ("cases", 0, "input"), "substituted"), (4, ("cases",), []),
                (4, ("cases", 0, "expected", "exit"), 99), (4, ("cases", 0, "actual", "exit"), False),
                (4, ("cases", 0, "actual", "state"), "other"), (4, ("kind",), "mock"),
                (4, ("surface",), "different CLI"), (4, ("artifact",), "1"*64),
                (4, ("fixture",), "2"*64), (4, ("revision",), "stale"), (4, ("status",), "inconclusive"),
                (4, ("environment",), "new OS"), (4, ("clean",), False), (4, ("preconditions",), "dirty"),
                (4, ("previous",), "other"), (4, ("baseline",), "other"), (4, ("regressions",), []),
                (4, ("regressions", 0, "actual", "output"), "wrong"),
            ]
            if title == "Refactoring":
                changes.extend([(1, ("cases",), good["records"][0]["cases"][:1]),
                                (4, ("resolution", "removed"), False)])
            for step, path, value in changes:
                with self.subTest(title=title, step=step, path=path, value=value):
                    proof.update(deepcopy(good))
                    row = proof["records"][step-1]
                    for key in path[:-1]:
                        row = row[key]
                    row[path[-1]] = value
                    state = replay()
                    self.assertEqual(state["cursor"], step)
                    self.assertEqual(state["tasks"][step-1]["status"], "paused")
                    self.assertTrue(all(item["status"] == "pending" for item in state["tasks"][step:]))
                    if path == ("environment",):
                        self.assertIn("environment", state["tasks"][3]["reason"])
            proof.update(deepcopy(good))
            self.assertIsNone(replay()["cursor"])
