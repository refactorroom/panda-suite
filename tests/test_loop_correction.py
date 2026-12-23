import unittest
from reviewer.loop import contract as c


class Protocol(unittest.TestCase):
    def test_behavior(self):
        args = dict(shape=True, red='mismatch', cause=True, green=True, invariant=True)
        self.assertTrue(c.corrected(**args))
        for k in args:
            self.assertFalse(c.corrected(**(args | {k: 'loader' if k == 'red' else False})))

    def test_next_action(self):
        groups = dict(reproduce='IMPLEMENTATION_DEFECT', repair_test='TEST_DEFECT',
                      prerequisite='ENVIRONMENT_FAILURE DEPENDENCY_UNAVAILABLE',
                      discover='SPECIFICATION_DEFECT', replan='PLAN_DEFECT',
                      stop='AUTHORIZATION_MISSING BUDGET_EXHAUSTED',
                      investigate='UNKNOWN', observe='EVIDENCE_INSUFFICIENT',
                      reconcile='STATE_CONFLICT', review='REVIEW_FINDING')
        for action, failures in groups.items():
            for failure in failures.split():
                self.assertEqual(c.disposition(failure), action)
        self.assertEqual(c.disposition('unclassified'), 'investigate')
