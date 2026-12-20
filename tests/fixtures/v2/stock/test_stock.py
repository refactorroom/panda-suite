import unittest

from stock import Stock


class ReservationTests(unittest.TestCase):
    def test_small_request(self):
        self.assertTrue(Stock(5).reserve(2))

    def test_too_large(self):
        self.assertFalse(Stock(5).reserve(6))
