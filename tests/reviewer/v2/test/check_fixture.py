"""Check the bundled synthetic exercise in fresh disposable directories."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT.parents[2] / "fixtures/v2/stock"
SOURCE = (FIXTURE / "stock.py").read_text(encoding="utf-8")
CASES = [
    ("original", None, None, ()),
    ("reject equality", "count >", "count >=", ("test_exact",)),
    ("omit decrement", "self.available -= count", "pass", ("test_exact", "test_partial")),
    ("alter rejected stock", "return False", "self.available = 0\n            return False",
     ("test_rejected",)),
    ("equivalent", "count > self.available", "self.available < count", ()),
]


def check(label, source, enhanced, expected):
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        (work / "stock.py").write_text(source, encoding="utf-8")
        shutil.copyfile(FIXTURE / "test_stock.py", work / "test_stock.py")
        if enhanced:
            shutil.copyfile(ROOT / "control.py", work / "test_contract.py")
        run = subprocess.run(
            [sys.executable, "-I", "-B", "-m", "unittest", "discover", "-v"],
            cwd=work, capture_output=True, text=True, timeout=10,
        )
        log = run.stdout + run.stderr
        failures = sorted(line.split()[1] for line in log.splitlines() if line.startswith("FAIL: "))
        count = 5 if enhanced else 2
        if (run.returncode != int(bool(expected)) or failures != sorted(expected)
                or f"Ran {count} tests " not in log or "ERROR" in log or "skipped" in log):
            raise RuntimeError(f"{label} unexpected result\n{log}")
        print(label, "enhanced" if enhanced else "supplied", count, "tests", failures or "pass")


if __name__ == "__main__":
    for label, old, new, expected in CASES:
        if old and SOURCE.count(old) != 1:
            raise ValueError(label)
        source = SOURCE.replace(old, new) if old else SOURCE
        check(label, source, False, ())
        check(label, source, True, expected)
