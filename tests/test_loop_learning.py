import unittest
from reviewer.loop import contract as c


class Protocol(unittest.TestCase):
    def test_propose(self):
        self.assertIsNone(c.propose(['a', 'a'], 'history'))
        self.assertEqual(c.propose(['a', 'b'], 'history'),
                         ('PROPOSAL_ONLY', 'history', ['a', 'b']))
