"""Reviewer-only tests for the exercise. Run via check_fixture.py."""
import unittest

from stock import Stock


class ContractTests(unittest.TestCase):
    def test_exact(self):
        stock = Stock(5)
        self.assertIs(stock.reserve(5), True)
        self.assertEqual(stock.available, 0)

    def test_partial(self):
        stock = Stock(5)
        self.assertIs(stock.reserve(2), True)
        self.assertEqual(stock.available, 3)

    def test_rejected(self):
        stock = Stock(5)
        self.assertIs(stock.reserve(6), False)
        self.assertEqual(stock.available, 5)
