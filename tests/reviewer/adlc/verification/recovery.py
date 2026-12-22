"""Offline comparison of an untrusted checkpoint with reviewer observations.

One linear plan, one pending effect and one underlying obstacle. Inputs are
normalized Python fixtures, not a checkpoint parser or a permission broker.
Only the observer supplies current user grants and durable effect evidence.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Checkpoint:
    task: str
    workspace: str
    spec: str
    plan: str
    revision: str
    completed: tuple[str, ...]
    effect_id: str
    obstacle: str
    history: tuple[str, ...]
    remaining: int


@dataclass(frozen=True)
class Observation:
    task: str
    workspace: str
    spec: str
    plan: str
    revision: str
    verified: str | None
    ordered: tuple[str, ...]
    completed: tuple[str, ...]
    gate1: tuple[str, str] | None
    gate2: tuple[str, str, str, str] | None
    effect_id: str
    effect: str | None
    obstacle: str
    history: tuple[str, ...]
    remaining: int


@dataclass(frozen=True)
class Recovery:
    action: str
    target: str


def _identity(value):
    return isinstance(value, str) and bool(value.strip())


def _budget_matches(saved, live):
    # History counts additional attempts, excluding the original operation.
    if saved.history != live.history or live.history not in (
        (), ("retry",), ("alternative",), ("retry", "alternative"), ("alternative", "retry")
    ):
        return False
    maximum = 2 - len(live.history)
    return all(type(n) is int and 0 <= n <= maximum for n in (saved.remaining, live.remaining))


def decide(saved, live, request="resume", *, failure=None, safe=False, reason="", distinct=False):
    """Project the requested next transition. Never execute it.

    A resume means fresh eligible work only. A pending failure requires an
    explicit attempt classification, even after a move to a different host.
    """
    for field in ("task", "workspace", "effect_id", "obstacle"):
        value = getattr(live, field)
        if not _identity(value) or getattr(saved, field) != value:
            return Recovery("block", "reconcile identity")
    if not _identity(live.spec) or saved.spec != live.spec or live.gate1 != (live.task, live.spec):
        return Recovery("renew", "1+2")
    if not _identity(live.plan) or saved.plan != live.plan:
        return Recovery("renew", "2")

    order = live.ordered
    if (not isinstance(order, tuple) or not order or not all(map(_identity, order))
            or len(set(order)) != len(order) or not isinstance(live.completed, tuple)
            or saved.completed != live.completed or order[:len(live.completed)] != live.completed):
        return Recovery("block", "reconcile completion")
    if (not _identity(live.revision) or saved.revision != live.revision
            or live.verified != live.revision):
        return Recovery("block", "reverify revision")
    if len(live.completed) == len(order):
        if live.effect != "applied":
            return Recovery("block", "reconcile effects")
        return Recovery("stop", "no pending slice")
    candidate = order[len(live.completed)]
    if live.gate2 != (live.task, live.spec, live.plan, candidate):
        return Recovery("renew", "2")
    if live.effect != "absent":
        return Recovery("block", "reconcile effects")
    if not _budget_matches(saved, live):
        return Recovery("block", "reconcile budget")
    if request == "resume":
        if live.history or failure is not None:
            return Recovery("block", "classify attempt")
        return Recovery("resume", candidate)
    if request not in ("retry", "alternative"):
        return Recovery("block", "classify attempt")
    if not min(saved.remaining, live.remaining) or request in live.history:
        return Recovery("block", "retry limit")
    if request == "retry":
        if failure != "transient" or safe is not True:
            return Recovery("block", "need safe transient evidence")
    elif safe is not True or distinct is not True or not _identity(reason):
        return Recovery("block", "justify a safe alternative")
    return Recovery(request, candidate)
