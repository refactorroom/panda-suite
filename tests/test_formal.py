"""Independent observations for Panda Test's optional bounded check."""

from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
lease = SimpleNamespace(**runpy.run_path(str(ROOT / "tests/fixtures/formal/lease.py")))
TAKEOVER = ("grant A", "expire", "grant B")


class LeaseChecks(unittest.TestCase):
    def test_shortest_witness_and_all_shorter_schedules(self):
        result = lease.explore(fenced=False)
        self.assertEqual(result["status"], "violation")
        witness = result["witness"]
        self.assertEqual(witness, TAKEOVER + ("write A",))
        self.assertEqual(result["depth"], len(witness))
        broken = lease.replay(witness, fenced=False)
        self.assertEqual(broken.tokens, (1, 2))
        self.assertEqual(broken.committed, 1)
        self.assertFalse(lease.invariant(broken))

        # Enumerate every legal prefix without deduplication or the search invariant.
        layer = [lease.Lease()]
        sizes = []
        for _ in witness:
            sizes.append(len(layer))
            for state in layer:
                if state.committed:
                    self.assertEqual(state.committed, max(state.tokens))
            layer = [child for state in layer for _, child in lease.transitions(state, False)]
        self.assertEqual(sizes, [1, 2, 4, 6])
        stale = {s.tokens for s in layer if s.committed == 1 and max(s.tokens) == 2}
        self.assertEqual(stale, {(1, 2), (2, 1)})

    def test_fencing_rejects_stale_retries_and_allows_the_current_writer(self):
        for first, second in (("A", "B"), ("B", "A")):
            takeover = (f"grant {first}", "expire", f"grant {second}")
            stale = (f"write {first}",)
            valid = (f"write {second}",)
            for fenced in (False, True):
                once = lease.replay(takeover + valid, fenced=fenced)
                self.assertEqual(once.committed, 2)
                self.assertIn(valid[0], dict(lease.transitions(once, fenced)))
                self.assertEqual(lease.replay(takeover + valid * 2, fenced=fenced), once)
            for prefix, token in ((takeover, 0), (takeover + valid, 2)):
                control = lease.replay(prefix, fenced=True)
                self.assertEqual(control.committed, token)
                self.assertEqual(lease.replay(prefix + stale * 2, fenced=True), control)
                self.assertEqual(lease.replay(prefix + stale, fenced=False).committed, 1)
            exhausted = lease.replay(takeover + ("expire",), fenced=True)
            self.assertEqual(list(lease.transitions(exhausted, True)), [])
        with self.assertRaises(KeyError):
            lease.replay(("grant A", "grant B"), fenced=True)

    def test_exhaustion_reports_scope_even_at_exact_limits(self):
        for depth, cap in ((6, 32), (5, 17)):
            self.assertEqual(lease.explore(fenced=True, depth_limit=depth, state_cap=cap),
                             dict(fenced=True, depth_limit=depth, state_cap=cap, status="complete",
                                  states=17, depth=5, witness=()))

    def test_truncation_and_interrupt_never_certify_the_model(self):
        for fenced in (False, True):
            for depth, cap, reason in ((3, 32, "depth limit"), (6, 12, "state cap"),
                                       (0, 32, "depth limit"), (6, 1, "state cap")):
                result = lease.explore(fenced=fenced, depth_limit=depth, state_cap=cap)
                self.assertEqual(result["status"], reason)
                self.assertEqual(result["witness"], ())
                self.assertLessEqual(result["depth"], depth)
                self.assertLessEqual(result["states"], cap)
        edge = lease.explore(fenced=False, depth_limit=4, state_cap=13)
        self.assertEqual(edge["status"], "violation")

        def interrupted(state, fenced):
            yield next(lease.transitions(state, fenced))
            raise KeyboardInterrupt

        with patch.dict(lease.explore.__globals__, transitions=interrupted):
            stopped = lease.explore(fenced=True)
        self.assertEqual((stopped["status"], stopped["states"], stopped["depth"]), ("interrupted", 2, 1))

    def test_interrupted_invariant_counts_only_finished_checks(self):
        for stop_at, count, depth in ((lease.Lease((1, 0), True), 1, 0), (lease.Lease(), 0, None)):
            def check(state):
                if state == stop_at:
                    raise KeyboardInterrupt
                return lease.invariant(state)

            with patch.dict(lease.explore.__globals__, invariant=check):
                result = lease.explore(fenced=True)
            self.assertEqual((result["status"], result["states"], result["depth"]),
                             ("interrupted", count, depth))

    def test_initial_violation_takes_no_steps(self):
        with patch.dict(lease.explore.__globals__, invariant=lambda state: False):
            result = lease.explore(fenced=True, depth_limit=0, state_cap=1)
        self.assertEqual((result["status"], result["witness"], result["depth"]), ("violation", (), 0))

    def test_invalid_bounds_and_switches(self):
        for key, bad in (("depth_limit", -1), ("depth_limit", True), ("state_cap", 0),
                         ("state_cap", 2.5), ("fenced", "false")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                lease.explore(**{"fenced": True, key: bad})

    def test_optional_guide_in_standalone_install(self):
        install = runpy.run_path(str(ROOT / "scripts/install-skills.py"))["install"]
        with TemporaryDirectory() as tmp:
            install(ROOT, Path(tmp), ["panda-test"])
            folder = Path(tmp) / "panda-test"
            entry = (folder / "SKILL.md").read_text()
            self.assertIn("references/formal.md", entry)
            self.assertIn("four linked observations", entry)
            self.assertIn("references/focused-mutation.md", entry)
            guide = " ".join((folder / "references/formal.md").read_text().lower().split())
            for term in ("breadth-first", "predecessor", "shortest", "incomplete",
                         "state cap", "runtime", "grant a", "write a"):
                self.assertIn(term, guide)
