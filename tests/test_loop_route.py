import unittest
from reviewer.loop import contract as c


class Protocol(unittest.TestCase):
    def test_scope(self):
        for signal in ('log', '', None):
            self.assertEqual(c.route(signal, 'full'), 'standalone')
        self.assertEqual(c.route('owner', 'question'), 'direct')
        self.assertEqual(c.route('policy', 'local'), 'bounded')
        self.assertEqual(c.route('policy', 'local', risk=True), 'full')
        self.assertEqual(c.route('owner', 'feature'), 'full')
        with self.assertRaises(ValueError):
            c.handoff(['A', 'B'], {}, 'r1')
        self.assertEqual(c.handoff(['A'], {'tests': 'r1', 'spec': 'r2'}, 'r1'),
                         ('A', ['tests']))
