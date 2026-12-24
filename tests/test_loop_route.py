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

    def test_coordinator_activation_contract(self):
        from pathlib import Path

        for owner in ('lead', 'craft'):
            with self.subTest(owner=owner):
                path = Path(__file__).resolve().parents[1] / 'skills' / f'panda-{owner}'
                entry = ' '.join((path / 'SKILL.md').read_text().split())
                self.assertNotIn('v1.1.0-draft.1', entry)
                for rule in (
                    'PANDA-LOOP automatically activates PANDA-ADLC',
                    'ADLC alone leaves LOOP unchanged',
                    'Withdrawing LOOP keeps ADLC',
                    'withdrawing ADLC disables both',
                    'no new authority',
                    'Reject numbered aliases',
                    'equal-authority conflicts',
                    'trusted project policy',
                    'quoted directives',
                ):
                    self.assertIn(rule, entry)
