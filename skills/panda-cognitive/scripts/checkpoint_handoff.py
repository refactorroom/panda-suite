"""Release a compact read-only handoff from host observations only."""
import json
from pathlib import Path
import runpy

_inventory = runpy.run_path(str(Path(__file__).with_name("checkpoint_inventory.py")))["inventory"]


def render(resume, sources, raw, expected_id):
    """Use only a trusted Resume and current source strings, never model prose.

    Validate the saved envelope independently. Re-observe on release so a
    change since prompt assembly cannot silently reuse the old result.
    """
    try:
        _inventory(raw, expected_id)
    except (ValueError, RecursionError, TypeError, AttributeError):
        raise ValueError("Checkpoint refused") from None
    view = json.loads(resume.project(expected_id, sources))
    details = []
    gaps = []
    for label, fact in view["checks"].items():
        state = fact["current result"]
        source = fact["current source"]
        history = fact["prior claim only"]
        evidence = fact["current evidence"]
        details.append(f"{label} (prior: {history}). Current {source} — {state}: {evidence}")
        if state != "pass":
            gaps.append((label, source))
    if gaps:
        label, source = gaps[0]
        action = f"Open checks: {', '.join(item[0] for item in gaps)}. Recheck {label} in {source} by inspection."
    else:
        action = "No open checks in this inspection. Other requirements remain unverified."
    return "\n".join((view["goal"] + ". Limits: " + ", ".join(view["limits"]),
                      " | ".join(details), action))
