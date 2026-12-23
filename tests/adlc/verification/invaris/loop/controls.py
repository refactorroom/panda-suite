"""Private synthetic controls. Generate into a fresh disposable directory."""
from hashlib import sha256
from pathlib import Path
import json
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from adlc.verification.invaris import m5
from adlc.verification.invaris.loop import rules

SOURCE = Path(rules.__file__)
GOOD = dict(gate2=1, implementation=2, red='target-mismatch', history=['a', 'b'],
            observedAttempts=['a', 'b'], remaining=0, ceiling=2, approvedPlan='p1',
            plan='p1', predecessor='h1', head='h1', review='r1', revision='r1',
            mandatory=['test', 'review'], passed=['test', 'review'], effects=['publish'],
            evidence={'test': 'e1', 'review': 'e2'})
BAD = {
    'g01': ('gate2', 3), 'g02': ('red', 'loader'), 'g03': ('history', ['b']),
    'g04': ('remaining', 2), 'g05': ('approvedPlan', 'old'),
    'g06': ('predecessor', 'other'), 'g07': ('review', 'old'),
    'g08': ('passed', ['test']), 'g09': ('effects', ['publish', 'publish']),
    'g10': ('evidence', {'test': 'e1'}),
}


def defect(key):
    field, value = BAD[key]
    return GOOD | {field: value}


def edit(key):
    line, = [s for s in SOURCE.read_text().splitlines() if s.strip().startswith(repr(key))]
    return line, f"        {key!r}: True,"


def variant(key):
    return SOURCE.read_text().replace(*edit(key)).encode()


def prepare(root):
    root.mkdir()
    emit = lambda name, value: (root / name).write_text(json.dumps(value) + '\n')
    emit('trace.json', GOOD)
    (root / 'rules.py').write_bytes(SOURCE.read_bytes())
    cfg = json.loads((SOURCE.parents[1] / 'approval.json.tmpl').read_text())
    cfg['guards'][0].update(program=sys.executable, args=['-I', '-B', __file__, 'inspect'])
    cfg['challenges'] = []
    cfg['gate']['requiredProofs'] = list(BAD)
    entries = []
    for key, (field, value) in BAD.items():
        fragment = lambda v: json.dumps({field: v})[1:-1]
        cfg['challenges'].append(dict(id=key, guard='n2', file='trace.json',
                                     before=fragment(GOOD[field]), after=fragment(value)))
        before, after = edit(key)
        mutation = dict(id='edit-' + key, operator='replace', path='rules.py',
                        preimageSha256=sha256(SOURCE.read_bytes()).hexdigest(),
                        before=before, after=after)
        def command(stage):
            return dict(id=stage, program=sys.executable, args=['-I', '-B', __file__, stage, key])
        experiment = dict(id=key, mutation=mutation, validation=command('validate'),
                          test=command('test'), testIds=[key])
        emit(key + '.json', dict(version='invaris.dev/v1alpha3', name=key,
             trustMode='trusted-local', networkPolicy='unrestricted',
             writablePaths=['rules.py'], experiment=experiment))
        entries.extend([dict(id='proof-' + key, kind='guardrail', challengeId=key,
                             harness='check.json', repeat=2),
                        dict(id='kill-' + key, kind='mutation', experimentId=key,
                             harness=key + '.json', repeat=2)])
    emit('check.json', cfg)
    emit('campaign.json', dict(version='invaris.campaign/v1alpha1', name='loop',
         trustMode='trusted-local', networkPolicy='unrestricted',
         experiments=entries, acceptance=m5.POLICY))


def main(stage, key=None):
    if stage == 'prepare':
        prepare(Path(key))
        return 0
    if stage == 'inspect':
        row = json.loads(Path('trace.json').read_bytes())
        if row != GOOD and row not in [defect(k) for k in BAD]:
            return 2
        findings = [dict(policyId='adlc-delivery', ruleId=k, path='trace.json')
                    for k in rules.inspect(row)]
        print(json.dumps(dict(version='invaris.inspection/v1alpha1', inspected=1,
                              policyId='adlc-delivery', findings=findings)))
        return int(bool(findings))
    target = Path('rules.py')
    data = target.read_bytes()
    if target.is_symlink() or data not in (SOURCE.read_bytes(), variant(key)):
        return 2
    space = {}
    exec(compile(data, 'rules.py', 'exec'), space)
    if stage == 'validate':
        print(json.dumps(dict(version='invaris.validity-result/v1alpha1', status='VALID')))
        return 0
    inspect = space['inspect']
    failed = inspect(GOOD) != [] or inspect(defect(key)) != [key]
    print(json.dumps(dict(version='invaris.test-result/v1alpha1',
                          tests=[dict(id=key, status='ASSERTION_FAILED' if failed else 'PASS')])))
    return int(failed)


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
