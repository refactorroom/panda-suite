"""Reviewer-only scope check for a successful full delivery projection."""
from ..check_trace import check_trace


def check_delivery(events, *, approved_scope, **bindings):
    """Bind the host's separate user grant to one task, spec, plan and slice.

    The reviewer supplies both inputs independently of the event stream.
    Neither this tuple nor a matching trace authenticates an approval.
    """
    expected = tuple(bindings.get(key) for key in ("task", "spec", "plan", "slice_id"))
    if approved_scope != expected:
        raise ValueError("outside approved scope")
    check_trace(events, **bindings)
