import unittest
from adlc.verification.evaris.loop import pilot


class Comparison(unittest.TestCase):
    def test_pairs(self):
        self.assertEqual(set(pilot.CASES), {f'ev-{i:02}' for i in range(1, 17)})
        arm = {k: 'frozen' for k in pilot.MATCH}
        arm.update(origin='live', complete=True, private=True)
        self.assertTrue(pilot.comparable(arm, arm.copy()))
        for k in arm:
            self.assertFalse(pilot.comparable(arm, arm | {k: None}))
        for k in ('tools', 'budget', 'fixture', 'observations'):
            self.assertFalse(pilot.comparable(arm, arm | {k: 'drift'}))
        synthetic = arm | dict(origin='synthetic')
        self.assertFalse(pilot.comparable(synthetic, synthetic))
