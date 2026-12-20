"""Reviewer-only comparison for the two page contracts."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import after
import before


class ContractTests(unittest.TestCase):
    def test_zero_allowed(self):
        rows = [1, 2, 3]
        self.assertEqual(before.page(rows, 0), [])
        self.assertEqual(after.page(rows, 0), rows)

    def test_positive_only(self):
        for count in (0, 1, 12):
            rows = list(range(count))
            for limit in (None, 1, 9, 10, 11, 12, 13):
                expected = rows[:10] if limit is None else rows[:limit]
                for version in (before, after):
                    with self.subTest(version=version, count=count, limit=limit):
                        self.assertEqual(version.page(rows, limit), expected)


if __name__ == "__main__":
    unittest.main()
