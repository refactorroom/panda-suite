import unittest
from reviewer.loop import contract as c


class Protocol(unittest.TestCase):
    def test_transitions(self):
        for path in ('PENDING ELIGIBLE RUNNING OBSERVING ACCEPTED RECONCILING ELIGIBLE',
                     'RUNNING INTERRUPTED RECONCILING BLOCKED RECONCILING ELIGIBLE',
                     'OBSERVING CORRECTING EXHAUSTED', 'OBSERVING ESCALATED RECONCILING'):
            states = path.split()
            for a, b in zip(states, states[1:]):
                self.assertTrue(c.edge(a, b))
        for a in ('BLOCKED', 'EXHAUSTED', 'INTERRUPTED'):
            self.assertFalse(c.edge(a, 'RUNNING'))
        for a in ('PENDING', 'CORRECTING'):
            self.assertFalse(c.edge(a, 'ACCEPTED'))

    def test_resume(self):
        state = dict(subject='w/r', predecessor='h', grants=['a'], history=['1'],
                     remaining=1, evidence=['e'], effect='absent')
        self.assertEqual(c.resume(state, state), 'ELIGIBLE')
        for key in state:
            self.assertEqual(c.resume(state, state | {key: None}), 'BLOCKED')
        self.assertEqual(c.resume(state, state | dict(effect='applied')), 'RETAIN')
        self.assertEqual(c.resume(state, state, cancelled=True), 'USER_CANCELLED')
        self.assertEqual(c.resume(state, state | dict(effect=None), cancelled=True), 'BLOCKED')
        self.assertEqual(c.resume(state, state | dict(predecessor='other')), 'BLOCKED')

    def test_audit_roundtrip(self):
        import json
        from io import StringIO
        import csv
        record = dict(remaining=1, history=['a'], pending='ref')
        tsv = StringIO()
        c.append_checkpoint(tsv, ['utc','s','d','pause','context','none','resume'], record)
        self.assertEqual(json.loads(next(csv.reader(StringIO(tsv.getvalue()), delimiter='\t'))[7]), record)
        self.assertEqual(len(tsv.getvalue().split('\t')), 8)
