import unittest
from adlc.verification.invaris.loop import controls as g


class Guards(unittest.TestCase):
    def test_isolation(self):
        self.assertEqual(g.rules.inspect(g.GOOD), [])
        self.assertEqual(list(g.BAD), ['g%02d' % n for n in range(1, 11)])
        for key in g.BAD:
            self.assertEqual(g.rules.inspect(g.defect(key)), [key])
            self.assertNotEqual(g.variant(key), g.SOURCE.read_bytes())

    def test_nested_decisions(self):
        from adlc.verification.invaris.loop.verify import check_result
        for proof, field, good, bad in [(True, 'status', 'PROVEN', 'UNPROVEN'),
                                        (False, 'verdict', 'KILLED', 'SURVIVED')]:
            correct = {'id': 'g01', field: good}
            check_result(correct, 'g01', proof)
            for update in ({field: bad}, {'id': 'g02'}):
                with self.assertRaises(ValueError):
                    check_result(correct | update, 'g01', proof)
