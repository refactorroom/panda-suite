import unittest

import after
import before


class PageTests(unittest.TestCase):
    def test_sizes(self):
        rows = list(range(12))
        for version in (before, after):
            for limit, expected in ((None, 10), (1, 1), (12, 12)):
                with self.subTest(version=version, limit=limit):
                    self.assertEqual(version.page(rows, limit), rows[:expected])
