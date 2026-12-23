import unittest
from reviewer.loop import contract as c


SCOPE = dict(workflowId='w', sliceId='S03', spec='s', plan='p',
             environment='env', policy='policy', revision='r')


class Protocol(unittest.TestCase):
    def test_required(self):
        event = dict(SCOPE, loopId='l', attemptIds=['1'], status='OBSERVING')
        checks = {'criterion': {'native', 'compliance', 'quality', 'behavior'}}
        verdicts = {k: 'PASS' for k in checks['criterion']}
        live = dict(SCOPE, grants=True, independent=True, ordered=True,
                    current=True, critical=False, results={'criterion': verdicts})
        def status(**updates):
            return c.assess([event], observed=live | updates, required=checks)[0]
        self.assertEqual(status(), 'ACCEPTED')
        for key in ('grants', 'independent', 'ordered', 'current'):
            self.assertEqual(status(**{key: False}), 'BLOCKED')
        for field in SCOPE:
            with self.subTest(binding=field):
                self.assertEqual(status(**{field: 'different'}), 'BLOCKED')
                self.assertEqual(status(**{field: None}), 'BLOCKED')
        for field in ('workflowId', 'sliceId', 'spec', 'plan', 'environment', 'policy'):
            wrong = event | {field: 'other'}
            self.assertEqual(c.assess([wrong], observed=live, required=checks)[0], 'BLOCKED')
        self.assertEqual(status(critical=True), 'BLOCKED')
        for key in verdicts:
            for value in ('FAIL', None, 'PENDING', 'CONFLICT'):
                changed = verdicts | {key: value}
                self.assertEqual(status(results={'criterion': changed}), 'BLOCKED')
        with self.assertRaises(ValueError):
            c.assess([event, event], observed=live, required=checks)

    def test_invalid_trace_cannot_be_approved(self):
        row = dict(SCOPE, loopId='l', attemptIds=['1'], status='PENDING')
        live = dict(SCOPE, grants=True, independent=True, ordered=True, current=True,
                    critical=False, results={'c': {'native': 'PASS'}})
        def evaluate(events):
            return c.assess(events, observed=live, required={'c': {'native'}})
        with self.assertRaises(ValueError):
            evaluate([row, row | dict(attemptIds=['2'], status='ACCEPTED')])
        self.assertEqual(evaluate([row])[0], 'BLOCKED')
        with self.assertRaises(ValueError):
            evaluate([row, row | dict(workflowId='other', attemptIds=['2'], status='ELIGIBLE')])
