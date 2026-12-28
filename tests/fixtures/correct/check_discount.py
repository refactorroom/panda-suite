"""Standalone regression for the checkout promotion. Run beside cart.py."""

import json
from pathlib import Path
import runpy


def check(total):
    expected = {"threshold": 90, "below": 99, "disabled": 100}
    actual = {"threshold": total(100), "below": total(99), "disabled": total(100, False)}
    failures = {}
    for case, value in actual.items():
        if type(value) is not int or value != expected[case]:
            failures[case] = f"expected {expected[case]}, got {value!r}"
    return actual, failures


if __name__ == "__main__":
    source = Path(__file__).with_name("cart.py")
    observed, errors = check(runpy.run_path(str(source))["total"])
    print(json.dumps({"observed": observed, "failures": errors}))
    raise SystemExit(int(bool(errors)))
