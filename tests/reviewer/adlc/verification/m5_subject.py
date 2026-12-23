"""Private Invaris adapter for fixed, reviewer-authored recovery experiments only."""
from pathlib import Path
import json
import sys
import types
import unittest

SOURCE = Path(__file__).with_name("recovery.py")
HISTORY = "test_adlc_m5.History.test_equal_counts_do_not_establish_history"
DRIFT = "test_adlc_n3.Resume.test_N3_stale_checkpoint_even_with_current_grants"
# The survivor changes a docstring. The syntax error must never reach the tests.
CASES = {
    "history": ("saved.history != live.history or ", "", HISTORY),
    "drift": ("saved.plan != live.plan", "False", DRIFT),
    "survivor": ("One linear plan", "A linear plan", HISTORY),
    "invalid": ("def _identity(value):", "def _identity(value)", HISTORY),
}


def variant(name):
    source = SOURCE.read_bytes()
    before, after, _ = CASES[name]
    if source.count(before.encode()) != 1:
        raise ValueError("ambiguous recovery mutation")
    return source.replace(before.encode(), after.encode())


def main(stage, name):
    # Do not put a mutable workspace on sys.path. Only compile exact known bytes.
    target = Path("recovery.py")
    if target.is_symlink() or not target.is_file():
        return 2
    data = target.read_bytes()
    if data not in (SOURCE.read_bytes(), variant(name)):
        return 2
    if stage == "validate":
        try:
            compile(data, "recovery.py", "exec")
        except SyntaxError:
            status = "INVALID"
        else:
            status = "VALID"
        print(json.dumps(dict(version="invaris.validity-result/v1alpha1", status=status)))
        return int(status == "INVALID")
    if stage != "test":
        return 2
    sys.path.insert(0, str(SOURCE.resolve().parents[3]))
    module = types.ModuleType("reviewer.adlc.verification.recovery")
    sys.modules[module.__name__] = module
    exec(compile(data, "recovery.py", "exec"), module.__dict__)
    test_id = CASES[name][2]
    suite = unittest.defaultTestLoader.loadTestsFromName(test_id)
    result = unittest.TestResult()
    suite.run(result)
    if (result.testsRun != 1 or result.errors or result.skipped
            or result.expectedFailures or result.unexpectedSuccesses):
        return 2
    for _, detail in result.failures:
        print(detail, file=sys.stderr)
    status = "ASSERTION_FAILED" if result.failures else "PASS"
    print(json.dumps(dict(version="invaris.test-result/v1alpha1",
                          tests=[dict(id=test_id, status=status)])))
    return int(bool(result.failures))


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
