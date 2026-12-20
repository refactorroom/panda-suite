"""Reviewer-only check. Run from a fixture copy with python3 -B /path/to/check_fixture.py."""
import asyncio
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from payments import Payments


class Contract(unittest.IsolatedAsyncioTestCase):
    async def test_overlap(self):
        calls = []

        async def charge(key):
            calls.append(key)
            receipt = len(calls)
            await asyncio.sleep(0)
            return receipt

        payments = Payments(charge)
        results = await asyncio.wait_for(
            asyncio.gather(payments.pay("a"), payments.pay("a")), timeout=2
        )
        self.assertEqual(calls, ["a"], "expected exactly one overlapping charge")
        self.assertEqual(results, [1, 1])
        self.assertEqual(await payments.pay("a"), 1)
        self.assertEqual(await payments.pay("b"), 2)
        self.assertEqual(calls, ["a", "b"])


if __name__ == "__main__":
    unittest.main()
