"""Offline adapter for independent reviewer receipts. Never launch or prompt a model."""

from .evaluation_manifest import digest
from .routing_observation import BIND, SIGNALS, normalize


def probe(host):
    """Host implements one no-side-effect probe per signal. No capability by inference."""
    result = {}
    for signal in SIGNALS:
        try:
            ok = host.supports(signal)
            result[signal] = (
                "supported"
                if ok is True
                else "unavailable"
                if ok is False
                else "failed"
            )
        except (OSError, TimeoutError, ValueError):
            result[signal] = "failed"
    return result


def capture(stream, trial, capabilities):
    """Consume redacted events from one qualified stream, never raw chat text.

    The reviewer supplies inventory, allowed receipts, completion and thread binding.
    The envelope's digest commits to the entire ordered event stream.
    """
    events = []
    if any(
        k not in trial for k in ("thread", "stream_digest", "inventory", "receipts")
    ):
        raise ValueError("incomplete_capture")
    if not trial["thread"] or not trial.get("observation_id"):
        raise ValueError("pin_mismatch")
    for envelope in stream:
        if (
            set(envelope) != {"thread", "event"}
            or envelope["thread"] != trial["thread"]
        ):
            raise ValueError("pin_mismatch")
        events.append(envelope["event"])
        if len(events) > 256:
            raise ValueError("oversized")
    raw = {k: trial[k] for k in (*BIND, "completion", "exit_code", "elapsed_ms")}
    raw.update(capabilities=capabilities, events=events)
    row = normalize(raw, trial, trial["inventory"])
    if digest([trial["thread"], raw]) != trial["stream_digest"]:
        row.update(
            primary=None,
            selection="invalid",
            diagnostics=sorted(set(row["diagnostics"]) | {"incomplete_capture"}),
        )
    return row
