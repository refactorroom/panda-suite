class Stock:
    def __init__(self, available):
        self.available = available

    def reserve(self, count):
        if count > self.available:
            return False
        self.available -= count
        return True
