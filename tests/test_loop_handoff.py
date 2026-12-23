import unittest
from reviewer.loop import contract as c


class Protocol(unittest.TestCase):
    def test_release_is_separate(self):
        self.assertEqual(c.handover('READY', ['notes']), ('READY', ['notes'], 'NO_DEPLOY'))
        self.assertEqual(c.route(None, 'feature'), 'standalone')
