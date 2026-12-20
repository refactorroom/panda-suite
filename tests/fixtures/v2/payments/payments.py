class Payments:
    def __init__(self, charge):
        self.charge = charge
        self.receipts = {}

    async def pay(self, key):
        if key not in self.receipts:
            self.receipts[key] = await self.charge(key)
        return self.receipts[key]
