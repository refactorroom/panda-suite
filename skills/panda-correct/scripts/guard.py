"""Replay a trusted regression against pinned bytes. No discovery or project writes."""

from hashlib import sha256
from subprocess import SubprocessError


def _text(value):
    return isinstance(value, str) and bool(value) and value.strip() == value


def _incidents(reports, key):
    events = {}
    for row in reports:
        if not isinstance(row, dict) or not all(_text(row.get(k)) for k in (
            "repository", "invariant", "occurrence", "revision", "evidence"
        )):
            raise ValueError("need canonical incident identifiers, revision and evidence")
        if (row["repository"], row["invariant"]) == key:
            events.setdefault(row["occurrence"], []).append((row["revision"], row["evidence"]))
    return events


def _covered(row, key, revision, exercised):
    if not isinstance(row, dict) or set(row) != {"repository", "invariant", "revision", "cases"}:
        return False
    cases = row["cases"]
    return ((row["repository"], row["invariant"]) == key and row["revision"] == revision
            and isinstance(cases, list) and bool(cases) and all(_text(c) for c in cases)
            and set(cases) <= exercised)


def replay(repository, invariant, reports, *, selected, authorized, sources, pins,
           guard, failures, neighbor, run, warnings, native=None):
    """Return a single review proposal keyed by repository and invariant.

    The host authenticates scope, grants, occurrence IDs, warning coverage and
    native evidence. Only supply trusted bytes and an isolated runner. For
    each case the runner returns None for pass or the exact failure reason.
    Keep the original warnings. Recompute retirement candidates on every run.
    """
    key = repository, invariant
    result = dict(key=key, native=native, runs={}, candidates=[])

    def finish(status):
        return dict(result, status=status)

    if selected is not True:
        return finish("INACTIVE")
    if not all(map(_text, key)):
        raise ValueError("missing repository or invariant")
    events = result["incidents"] = _incidents(reports, key)
    if len(events) < 2:
        return finish("INSUFFICIENT")
    if authorized is not True:
        return finish("DENIED")

    lanes = ("old", "fixed", "challenge")
    sources = dict(sources)
    if (set(sources) != set(lanes)
            or not all(isinstance(b, bytes) and b for b in (*sources.values(), guard))
            or len(set(sources.values())) != 3):
        return finish("INCONCLUSIVE")
    revisions = {k: sha256(v).hexdigest() for k, v in {**sources, "guard": guard}.items()}
    result["revisions"] = revisions
    linked = {revision for links in events.values() for revision, _ in links}
    if revisions != pins or revisions["old"] not in linked:
        return finish("STALE")
    if (not _text(neighbor) or not isinstance(failures, dict)
            or set(failures) != {"old", "challenge"}
            or not all(isinstance(row, dict) and row and neighbor not in row
                       and all(_text(k) and _text(v) for k, v in row.items())
                       for row in failures.values())):
        raise ValueError("pin the expected failures and a separate valid neighbor")
    exercised = failures["old"].keys() | failures["challenge"].keys()
    green = dict.fromkeys(exercised | {neighbor})
    for lane in lanes:
        try:
            code, cases = run(guard, sources[lane])
        except (OSError, SubprocessError, ValueError, TypeError) as error:
            result["runs"][lane] = type(error).__name__
            return finish("INCONCLUSIVE")
        if isinstance(cases, dict):
            cases = cases.copy()
        result["runs"][lane] = dict(exit=code, cases=cases)
        if (type(code) is not int or code not in (0, 1) or not isinstance(cases, dict)
                or cases.keys() != green.keys() or any(v is not None and not _text(v)
                                                       for v in cases.values())
                or code != int(any(cases.values()))):
            return finish("INCONCLUSIVE")
        if lane == "challenge" and code == 0:
            return finish("SURVIVED")
        if cases != green | failures.get(lane, {}):
            return finish("MISMATCH")

    result["fallback"] = "VERIFIED"
    if native is not None and not (
        isinstance(native, dict) and native.get("status") == "PROVEN"
        and native.get("verified") is True and native.get("compatible") is True
        and (native.get("repository"), native.get("invariant")) == key
        and native.get("revision") == revisions["fixed"] and _text(native.get("evidence"))
    ):
        return finish("OPEN")
    result["candidates"] = [name for name, row in warnings.items()
                            if _text(name) and _covered(row, key, revisions["fixed"], exercised)]
    return finish("VERIFIED")
