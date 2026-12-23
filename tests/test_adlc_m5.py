"""Independent controls for V05. Keep the remaining budget valid on both sides."""
from dataclasses import replace
import unittest

from test_adlc_n3 import CURRENT, EMITTED, Recovery, decide


class History(unittest.TestCase):
    def test_equal_counts_do_not_establish_history(self):
        saved = replace(EMITTED, history=("alternative",), remaining=1)
        live = replace(CURRENT, history=("retry",), remaining=1)
        action = dict(request="alternative", safe=True, distinct=True, reason="check receipt")
        self.assertEqual(decide(replace(saved, history=live.history), live, **action),
                         Recovery("alternative", "S2"))
        self.assertEqual(decide(saved, live, **action), Recovery("block", "reconcile budget"))


class MutationControls(unittest.TestCase):
    def test_unapproved_bytes_refused_before_execution(self):
        import subprocess
        import sys
        import tempfile
        from pathlib import Path
        from reviewer.adlc.verification import m5_subject

        with tempfile.TemporaryDirectory() as root:
            Path(root, "recovery.py").write_text("print('unexpected execution')")
            for stage in ("validate", "test"):
                process = subprocess.run([sys.executable, "-I", "-B", m5_subject.__file__,
                                          stage, "history"], cwd=root, capture_output=True,
                                         timeout=10)
                self.assertEqual((process.returncode, process.stdout, process.stderr), (2, b"", b""))

    def test_setup_failure_cannot_kill(self):
        from adlc.verification.invaris import m5

        key = "history"
        test = m5.subject.HISTORY
        result = dict(id=key, mutationId="edit-history", verdict="KILLED",
                      mutation=dict(path="recovery.py",
                                    beforeSha256=m5.g4.digest(m5.subject.SOURCE.read_bytes()),
                                    afterSha256=m5.g4.digest(m5.subject.variant(key))),
                      testIds=[test], baseline=dict(tests=[dict(id=test, status="PASS")]),
                      validation=dict(validity="VALID"),
                      tests=dict(tests=[dict(id=test, status="ERROR")]))
        with self.assertRaisesRegex(ValueError, "mutant"):
            m5.verify_mutation(key, result)
