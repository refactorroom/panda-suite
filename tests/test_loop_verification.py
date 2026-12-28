"""Read-only compatibility checks for offline LOOP comparisons."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from adlc.verification.evaris.loop import verify as verifier
from adlc.verification.evaris.prepare import digest, inventory, write

CURRENT = 'panda-loop'
HISTORICAL = 'panda-loop-001'


class PairVerification(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        # Two cases are enough to exercise order while retaining all input checks.
        self.cases = list(verifier.CASES)[:2]
        self.enterContext(patch.object(verifier, 'CASES', self.cases))
        self.runs = {}
        for arm in ('baseline', 'candidate'):
            tasks = []
            base = self.root / arm
            for key in self.cases:
                workspace = f'run/{key}/specialist'
                folder = base / 'workspaces' / workspace
                prompt = key.encode()
                write(base / 'tasks' / f'{key}.txt', prompt)
                write(folder / 'TASK.txt', prompt)
                write(folder / 'math_ops.py', b'pass')
                write(folder / 'scope.txt', b'local')
                for n in range(8):
                    write(folder / f'.evaris-instructions/{n:03}.txt', arm.encode())
                files = [dict(path=p, sha256=h) for p, h in inventory(folder).items()]
                tasks.append(dict(caseId=key, workspace=workspace, armId='specialist',
                                  initialFiles=files, generatedFiles=[], fixtureDigest='fixture',
                                  oracleDigest='oracle', taskDigest=digest(prompt),
                                  promptDigest=digest(prompt), instructions=[
                                      dict(revision=digest(arm.encode())) for _ in range(8)]))
            self.runs[arm] = dict(id='run', mode='acceptance', experimentId=CURRENT, tasks=tasks)

    def seal(self):
        for arm, run in self.runs.items():
            (self.root / arm / 'prepare.out').write_text(json.dumps(run))
        pins = inventory(self.root)
        pins.pop('inventory.json', None)
        (self.root / 'inventory.json').write_text(json.dumps(pins))

    def check_pair(self, error=None):
        before = inventory(self.root)
        if error:
            with self.assertRaisesRegex(ValueError, error):
                verifier.verify(self.root)
        else:
            self.assertIsNone(verifier.verify(self.root))
        self.assertEqual(inventory(self.root), before)

    def test_pair_ids(self):
        for a, b in ((CURRENT, CURRENT), (HISTORICAL, HISTORICAL),
                     (HISTORICAL, CURRENT), (CURRENT, HISTORICAL)):
            with self.subTest(a=a, b=b):
                self.runs['baseline']['experimentId'] = a
                self.runs['candidate']['experimentId'] = b
                self.seal()
                self.check_pair(None if a == b else 'mixed experiment')

    def test_invalid_metadata(self):
        run = self.runs['baseline']
        for invalid in (None, '', [], {}, 1, 'other', 'PANDA-LOOP', CURRENT + ' '):
            with self.subTest(invalid=invalid):
                run['experimentId'] = invalid
                self.seal()
                self.check_pair('unexpected experiment')
        del run['experimentId']
        self.seal()
        self.check_pair('unexpected experiment')
        run.update(experimentId=CURRENT, mode='preview')
        self.seal()
        self.check_pair('mode')

    def test_historical_integrity(self):
        for run in self.runs.values():
            run['experimentId'] = HISTORICAL
        tasks = self.runs['candidate']['tasks']
        task = tasks[0]
        for key, bad, error in (
            ('workspace', 'elsewhere', 'wrong workspace'),
            ('initialFiles', [], 'missing input'),
            ('instructions', [], 'missing instructions'),
            ('instructions', [dict(revision='wrong')] * 8, 'instruction drift'),
            ('oracleDigest', 'other', 'different cases'),
            ('fixtureDigest', 'other', 'different cases'),
            ('promptDigest', 'other', 'changed prompt'),
        ):
            with self.subTest(key=key, error=error), patch.dict(task, {key: bad}):
                self.seal()
                self.check_pair(error)
        tasks.reverse()
        self.seal()
        self.check_pair('incomplete cases')
        tasks.reverse()
        self.seal()
        (self.root / 'candidate' / 'tasks' / f'{self.cases[0]}.txt').write_bytes(b'changed')
        self.check_pair('inventory changed')
        self.seal()
        self.check_pair('changed prompt')

    def test_identical_treatments_are_rejected(self):
        task = self.runs['candidate']['tasks'][0]
        folder = self.root / 'candidate' / 'workspaces' / task['workspace']
        for path in (folder / '.evaris-instructions').iterdir():
            path.write_bytes(b'baseline')
        original = self.runs['baseline']['tasks'][0]
        task.update(original)
        for metadata in ({}, {'path': 'renamed.txt'}):
            with self.subTest(metadata=metadata):
                task['instructions'] = [ins | metadata for ins in original['instructions']]
                self.seal()
                self.check_pair('missing treatment')
