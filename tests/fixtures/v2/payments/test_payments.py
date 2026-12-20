import asyncio
import unittest

from payments import Payments


class PaymentTests(unittest.IsolatedAsyncioTestCase):
    async def test_retry(self):
        calls = []

        async def charge(key):
            calls.append(key)
            await asyncio.sleep(0)
            return len(calls)

        payments = Payments(charge)
        self.assertEqual(await payments.pay("a"), 1)
        self.assertEqual(await payments.pay("a"), 1)
        self.assertEqual(calls, ["a"])
