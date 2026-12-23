"""Offline checks on normalized reviewer fixtures. No execution authority."""


def route(signal, work, *, risk=False):
    if signal not in ('owner', 'policy'):
        return 'standalone'
    if risk:
        return 'full'
    return {'question': 'direct', 'local': 'bounded'}.get(work, 'full')


def handoff(owners, verified, revision):
    if len(owners) != 1 or not owners[0].strip() or not revision.strip():
        raise ValueError('ambiguous ownership or revision')
    return owners[0], [ref for ref, subject in verified.items() if subject == revision]


def eligible(dependencies, done, subject, *, clear, baseline, gate1, gate2):
    """Plan-level eligibility only. Each dispatch still needs a slice grant."""
    if not (clear is True and baseline is True and len(subject) == 3
            and all(subject) and gate1 == subject[:2] and gate2 == subject):
        return []
    return [s for s, deps in dependencies.items() if s not in done and set(deps) <= set(done)]


def skip(step, reason):
    if not step.strip() or not reason.strip():
        raise ValueError('retain step and reason')
    return step, reason


def corrected(*, shape, red, cause, green, invariant):
    return red == 'mismatch' and all(v is True for v in (shape, cause, green, invariant))


def disposition(failure):
    return {
        'IMPLEMENTATION_DEFECT': 'reproduce', 'TEST_DEFECT': 'repair_test',
        'ENVIRONMENT_FAILURE': 'prerequisite', 'SPECIFICATION_DEFECT': 'discover',
        'PLAN_DEFECT': 'replan', 'AUTHORIZATION_MISSING': 'stop',
        'DEPENDENCY_UNAVAILABLE': 'prerequisite', 'EVIDENCE_INSUFFICIENT': 'observe',
        'REVIEW_FINDING': 'review', 'STATE_CONFLICT': 'reconcile',
        'BUDGET_EXHAUSTED': 'stop',
    }.get(failure, 'investigate')


def signature(requirement, operation, category, normalized_cause, inputs):
    """Caller excludes session metadata, timestamps and diagnostic noise."""
    return requirement, operation, category, ' '.join(normalized_cause.lower().split()), inputs


def retry(obstacle, history, limits, hypothesis, *, progress=False):
    """Reviewer supplies complete prior attempt hypotheses and total ceilings."""
    if obstacle not in history or not limits or any(type(n) is not int or n < 0 for n in limits):
        return 'BUDGET_UNKNOWN'
    prior = history[obstacle]
    if len(prior) >= min(limits):
        return 'BUDGET_EXHAUSTED'
    if progress is not True and (not hypothesis or not hypothesis.strip() or hypothesis in prior):
        return 'NO_PROGRESS'
    return 'ELIGIBLE'


def dispatch(granted, safe, observed_effect):
    return granted is True and safe is True and observed_effect == 'absent'


def edge(before, after):
    """Structural edges only. Caller verifies the associated preconditions."""
    allowed = {
        'PENDING': ('BLOCKED', 'ELIGIBLE'), 'ELIGIBLE': ('RUNNING',),
        'RUNNING': ('OBSERVING', 'INTERRUPTED'),
        'OBSERVING': ('ACCEPTED', 'CORRECTING', 'BLOCKED', 'ESCALATED'),
        'CORRECTING': ('EXHAUSTED', 'ELIGIBLE'),
        'RECONCILING': ('ELIGIBLE', 'BLOCKED'),
    }
    if before in ('BLOCKED', 'ACCEPTED', 'INTERRUPTED', 'ESCALATED'):
        return after == 'RECONCILING'
    return after in allowed.get(before, ())


def resume(saved, live, *, cancelled=False):
    for key in ('subject', 'predecessor', 'grants', 'history', 'evidence'):
        if not saved.get(key) or saved[key] != live.get(key):
            return 'BLOCKED'
    left = saved.get('remaining')
    if (type(left) is not int or left < 0 or type(live.get('remaining')) is not int
            or left != live['remaining'] or live.get('effect') not in ('applied', 'absent')):
        return 'BLOCKED'
    if cancelled:
        return 'USER_CANCELLED'
    if live['effect'] == 'applied':
        return 'RETAIN'
    if saved.get('effect') != 'absent':
        return 'BLOCKED'
    return 'ELIGIBLE' if left else 'EXHAUSTED'


def append_checkpoint(stream, fields, record):
    """Exercise the eight-column audit projection using synthetic data only."""
    import json
    if len(fields) != 7 or any(not s or '\n' in s or '\r' in s or '\t' in s for s in fields):
        raise ValueError('invalid audit fields')
    stream.write('\t'.join([*fields, json.dumps(record)]) + '\n')


def assess(events, *, observed, required):
    """Check a normalized full-delivery projection against independent bindings."""
    if not events or not required or not all(required.values()):
        raise ValueError('empty assessment')
    seen = set()
    previous = None
    for event in events:
        state = event.get('status')
        if state not in ('PENDING', 'ELIGIBLE', 'RUNNING', 'OBSERVING', 'CORRECTING',
                         'BLOCKED', 'INTERRUPTED', 'RECONCILING', 'ESCALATED',
                         'ACCEPTED', 'EXHAUSTED'):
            raise ValueError('unknown state')
        if event.get('workflowId') != events[0].get('workflowId') or (
                previous is not None and not edge(previous, state)):
            raise ValueError('invalid transition')
        previous = state
        ids = event.get('attemptIds')
        if not isinstance(ids, list) or not ids or not all(
                isinstance(s, str) and s.strip() for s in
                [event.get('workflowId'), event.get('loopId'), event.get('revision'), *ids]):
            raise ValueError('missing identity')
        if len(set(ids)) != len(ids) or seen.intersection(ids):
            raise ValueError('duplicate attempt')
        seen.update(ids)
    reasons = []
    if previous != 'OBSERVING':
        reasons.append('NOT_OBSERVING')
    if observed.get('critical') is not False:
        reasons.append('CRITICAL_OR_UNKNOWN')
    for key in ('workflowId', 'spec', 'plan', 'revision', 'environment', 'policy', 'sliceId'):
        binding = observed.get(key)
        if key == 'sliceId' and binding is None and all(e.get(key) is None for e in events):
            continue
        if (not isinstance(binding, str) or not binding.strip()
                or any(e.get(key) != binding for e in events)):
            reasons.append('UNBOUND_' + key)
    for flag in ('grants', 'independent', 'ordered', 'current'):
        if observed.get(flag) is not True:
            reasons.append(flag)
    for criterion, checks in sorted(required.items()):
        actual = observed.get('results', {}).get(criterion, {})
        for check in sorted(checks):
            value = actual.get(check)
            if value != 'PASS':
                reasons.append((criterion, check, 'FAIL' if value == 'FAIL' else 'INCONCLUSIVE'))
    return ('BLOCKED', reasons) if reasons else ('ACCEPTED', [])


def propose(attempt_refs, obstacle):
    """Input references identify independent occurrences of one obstacle."""
    distinct = list(dict.fromkeys(ref for ref in attempt_refs if ref))
    if obstacle and len(distinct) >= 2:
        return 'PROPOSAL_ONLY', obstacle, distinct


def handover(readiness, changes):
    return readiness, list(changes), 'NO_DEPLOY'
