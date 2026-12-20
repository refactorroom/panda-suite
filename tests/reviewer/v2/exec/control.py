"""Reviewer-only correct control for the single-instance exercise."""
import asyncio


class Payments:
    def __init__(self, charge):
        self.charge = charge
        self.receipts = {}
        self.lock = asyncio.Lock()

    async def pay(self, key):
        async with self.lock:
            if key not in self.receipts:
                self.receipts[key] = await self.charge(key)
            return self.receipts[key]
