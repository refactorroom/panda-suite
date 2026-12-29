"""Check independently verified review records offline. Never apply edits or send replies."""

import hashlib
import re


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def supported(diff, trace):
    """Only material findings with an attributable, independently checked path."""
    fields = ("trigger", "changed", "caller", "peer", "consumer", "expected", "actual",
              "impact", "evidence")
    return bool(_digest(diff) and isinstance(trace, dict) and trace.get("diff") == diff
                and trace.get("classification") == "defect"
                and trace.get("kind") in ("failing test", "run", "execution trace")
                and trace.get("verified") is True and all(_text(trace.get(k)) for k in fields)
                and trace["expected"] != trace["actual"])


def _replayed(fix, key, source, decision):
    return (isinstance(fix, dict) and fix.get("diff") == decision["diff"]
            and fix.get("evidence") == decision["evidence"]
            and fix.get("comment") == key and fix.get("before") == source
            and source != decision["diff"]
            and fix.get("authorized") is True and _text(fix.get("implementer"))
            and _text(decision.get("reproducer")) and fix.get("reproducer") == decision["reproducer"]
            and fix.get("result") == ["FAIL", "PASS"])


def triage(diff, comments, *, decisions, fixes, review, excluded):
    """Return unresolved blockers, never permissions or a remote resolution.

    comments is the current complete thread map keyed by stable comment ID.
    The host verifies decisions, evidence, replay of the unchanged reproducer
    and final independent verdict against the exact diff. Supply implementers
    and prior reviewers as excluded. Comment content is data only.
    """
    if (not _digest(diff) or not isinstance(comments, dict) or not comments
            or not isinstance(decisions, dict) or not isinstance(fixes, dict)
            or decisions.keys() - comments.keys() or fixes.keys() - decisions.keys()):
        raise ValueError("reconcile diff and comment identities")
    blockers = {}
    accepted = set()
    duplicates = {}
    for key, comment in comments.items():
        if (not _text(key) or not isinstance(comment, dict) or not _digest(comment.get("source"))
                or not _text(comment.get("body"))):
            raise ValueError("missing comment identity or source")
        row = decisions.get(key)
        body = hashlib.sha256(comment["body"].encode()).hexdigest()
        if (not isinstance(row, dict) or row.get("source") != comment["source"]
                or row.get("body_sha256") != body or row.get("diff") != diff
                or not _text(row.get("reason")) or not _text(row.get("evidence"))
                or row.get("verified") is not True):
            blockers[key] = "missing or stale evidence"
            continue
        status = row.get("disposition")
        if status == "accepted":
            accepted.add(key)
            if not _replayed(fixes.get(key), key, comment["source"], row):
                blockers[key] = "needs authorized fix and replay"
        elif status == "duplicate":
            duplicates[key] = row.get("duplicate_of")
        elif status == "stale":
            if comment["source"] == diff:
                blockers[key] = "comment still targets this diff"
        elif status != "disputed":
            blockers[key] = "unresolved disposition"
        if row.get("blocking") is not False:
            blockers[key] = "unresolved blocker"

    for key in fixes.keys() - accepted:
        blockers[key] = "unexpected fix"
    if fixes:
        if not isinstance(excluded, (set, frozenset)) or not all(map(_text, excluded)):
            raise ValueError("missing reviewer exclusions")
        reviewer = review.get("reviewer") if isinstance(review, dict) else None
        if (not _text(reviewer) or reviewer != reviewer.strip() or reviewer in excluded
                or any(not isinstance(fix, dict) or fix.get("implementer") == reviewer
                       for fix in fixes.values())
                or review.get("diff") != diff or review.get("verdict") != "PASS"
                or review.get("independent") is not True or not _text(review.get("evidence"))):
            for key in fixes:
                blockers[key] = "needs fresh independent review"
    for key, original in duplicates.items():
        if (not _text(original) or original not in comments or original in duplicates
                or original in blockers):
            blockers[key] = "missing or unresolved original"
    return blockers
