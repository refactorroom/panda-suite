import unittest
from reviewer.loop import contract as c


class Protocol(unittest.TestCase):
    def test_retry(self):
        obstacle = c.signature('R', 'build', 'defect', 'bad  input', 'rev')
        self.assertEqual(obstacle, c.signature('R', 'build', 'defect', 'Bad input', 'rev'))
        used = {obstacle: ['h1']}
        for limits, idea, expected in [([2], 'h1', 'NO_PROGRESS'), ([None], 'h2', 'BUDGET_UNKNOWN'),
                                       ([1, 8], 'h2', 'BUDGET_EXHAUSTED'), ([2], 'h2', 'ELIGIBLE')]:
            self.assertEqual(c.retry(obstacle, used, limits, idea), expected)
        self.assertEqual(c.retry(obstacle, {}, [3], 'h1'), 'BUDGET_UNKNOWN')

    def test_effects(self):
        calls = []
        for grant, safe, effect in [(False, True, 'absent'), (True, False, 'absent'),
                                    (True, True, None), (True, True, 'applied')]:
            if c.dispatch(grant, safe, effect):
                calls.append('push')
        self.assertEqual(calls, [])
        self.assertTrue(c.dispatch(True, True, 'absent'))
