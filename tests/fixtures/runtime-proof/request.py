"""Before revision of the verifier request in a trusted disposable project."""
import json
from pathlib import Path
import subprocess
import sys


def invoke(*args):
    result = subprocess.run(["node", "../bootstrap.cjs", *args], input=features, capture_output=True)
    if result.returncode:
        sys.stderr.buffer.write(result.stderr)
        sys.exit(result.returncode)
    return json.loads(result.stdout)


def trace(event):
    with Path("trace").open("a") as stream:
        print(event, file=stream)


def generate():
    proposal = invoke("preview", "ledger")
    trace("preview")
    # The fixture grants only this disposable project and its one CLI action.
    assert proposal["target"] == ".agents/skills/verify-ledger"
    approval = proposal["digest"] if sys.argv[2] == "--allow" else "denied"
    invoke("apply", "ledger", ".agents/skills", approval)
    trace("emitted")


assert sys.argv[1:] in (["verify", "--allow"], ["verify", "--deny"])
features = json.dumps([json.loads(Path("features.json").read_text())[0]]).encode()
inventory = invoke("inspect")
assert any(item["path"] == "cli.cjs" and item["cli"] for item in inventory["files"])
trace("discovered cli.cjs")
print("requested", flush=True)
