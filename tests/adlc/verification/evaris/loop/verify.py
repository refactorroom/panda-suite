"""Check an offline pair independently of any claimed live result."""
import json
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from adlc.verification.evaris.loop.pilot import CASES, inventory, digest


def verify(root):
    pins = json.loads((root / 'inventory.json').read_bytes())
    current = inventory(root)
    current.pop('inventory.json')
    if pins != current:
        raise ValueError('inventory changed')
    experiment = None
    pairs = []
    for arm in ('baseline', 'candidate'):
        base = root / arm
        run = json.loads((base / 'prepare.out').read_bytes())
        tasks = run['tasks']
        if [t['caseId'] for t in tasks] != list(CASES):
            raise ValueError('incomplete cases')
        if run.get('mode') != 'acceptance':
            raise ValueError(f'{arm}: expected acceptance mode')
        identifier = run.get('experimentId')
        if identifier not in ('panda-loop', 'panda-loop-001'):
            raise ValueError(f'{arm}: unexpected experiment ID')
        if experiment is not None and identifier != experiment:
            raise ValueError('mixed experiment IDs')
        experiment = identifier
        for t in tasks:
            expected = f"{run['id']}/{t['caseId']}/specialist"
            if t['workspace'] != expected or t['armId'] != 'specialist':
                raise ValueError('wrong workspace')
            files = inventory(base / 'workspaces' / expected)
            allowed = {f['path']: f['sha256'] for f in t['initialFiles'] + t['generatedFiles']}
            if files != allowed or set(files) != {'scope.txt', 'math_ops.py', 'TASK.txt'} | {
                    f'.evaris-instructions/{n:03}.txt' for n in range(8)}:
                raise ValueError('leaked or missing input')
            if len(t['instructions']) != 8:
                raise ValueError('missing instructions')
            for n, ins in enumerate(t['instructions']):
                if files[f'.evaris-instructions/{n:03}.txt'] != ins['revision']:
                    raise ValueError('instruction drift')
            task = base / 'tasks' / (t['caseId'] + '.txt')
            if files['TASK.txt'] != t['promptDigest'] or digest(task.read_bytes()) != t['taskDigest']:
                raise ValueError('changed prompt')
        pairs.append(tasks)
    for a, b in zip(*pairs, strict=True):
        if any(a[k] != b[k] for k in ('caseId', 'promptDigest', 'fixtureDigest', 'oracleDigest')):
            raise ValueError('different cases')
        if all(x['revision'] == y['revision']
               for x, y in zip(a['instructions'], b['instructions'], strict=True)):
            raise ValueError('missing treatment')


if __name__ == '__main__':
    verify(Path(sys.argv[1]))
