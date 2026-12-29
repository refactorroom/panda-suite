"""Finite lease handoff experiment. No clocks, renewal or external writes."""

from collections import deque
from dataclasses import dataclass, replace
import json


@dataclass(frozen=True)
class Lease:
    tokens: tuple[int, int] = (0, 0)
    active: bool = False
    committed: int = 0  # Token of the last accepted write in this grant, or none.


def transitions(state, fenced):
    latest = max(state.tokens)
    if state.active:
        yield "expire", replace(state, active=False)
    for i, client in enumerate("AB"):
        token = state.tokens[i]
        if not state.active and not token:
            tokens = list(state.tokens)
            tokens[i] = latest + 1
            yield f"grant {client}", Lease(tuple(tokens), True)
        if state.active and token:
            accepted = not fenced or token == latest
            yield f"write {client}", replace(state, committed=token) if accepted else state


def invariant(state):
    return state.committed in (0, max(state.tokens))


def replay(actions, *, fenced):
    state = Lease()
    for action in actions:
        state = dict(transitions(state, fenced))[action]
    return state


def explore(*, fenced, depth_limit=6, state_cap=32):
    """Count distinct states checked, including the initial state at depth zero."""
    if type(fenced) is not bool:
        raise ValueError("fenced must be a boolean")
    if type(depth_limit) is not int or depth_limit < 0:
        raise ValueError("depth_limit must be a nonnegative integer")
    if type(state_cap) is not int or state_cap < 1:
        raise ValueError("state_cap must include the initial state")

    start = Lease()
    pending = deque([(start, 0)])
    predecessor = {start: None}
    progress = (0, None)

    def report(status, witness=()):
        checked, deepest = progress
        return dict(fenced=fenced, depth_limit=depth_limit, state_cap=state_cap,
                    status=status, states=checked, depth=deepest, witness=witness)

    try:
        valid = invariant(start)
        progress = (1, 0)
        if not valid:
            return report("violation")
        while pending:
            state, depth = pending.popleft()
            for action, child in transitions(state, fenced):
                if child in predecessor:
                    continue
                if depth == depth_limit:
                    return report("depth limit")
                if len(predecessor) == state_cap:
                    return report("state cap")
                valid = invariant(child)
                progress = (len(predecessor) + 1, depth + 1)
                predecessor[child] = state, action
                if not valid:
                    path = []
                    while child != start:
                        child, step = predecessor[child]
                        path.append(step)
                    return report("violation", tuple(reversed(path)))
                pending.append((child, depth + 1))
    except KeyboardInterrupt:
        return report("interrupted")
    return report("complete")


if __name__ == "__main__":
    for fenced in (False, True):
        result = explore(fenced=fenced)
        print(json.dumps(result))
        if result["status"] == "violation":
            if invariant(replay(result["witness"], fenced=fenced)):
                raise SystemExit("witness did not reproduce")
        if result["status"] != ("complete" if fenced else "violation"):
            raise SystemExit("unexpected or incomplete search")
