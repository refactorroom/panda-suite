"""Before revision of a disposable CLI. Trace is separate from user output."""
from pathlib import Path
import sys


def trace(event):
    with Path("trace").open("a") as stream:
        print(event, file=stream)


def parse(args):
    trace("parse")
    if not args or len(args) % 2:
        raise ValueError("missing value")
    values = {}
    for key, value in zip(args[::2], args[1::2]):
        if key != "--name":
            raise ValueError("unknown option")
        trace(f"accept {key}={value}")
        values[key] = value
    return values


try:
    options = parse(sys.argv[1:])
    name = parse(sys.argv[1:])["--name"]
    if not name.isalpha():
        raise ValueError("invalid name")
except ValueError as error:
    print(error)
    sys.exit(2)

print("accepted", name)
with Path("ledger").open("a") as ledger:
    print(name, file=ledger)
print("saved", options["--name"])
