"""A shared interface can break even when both workers pass in isolation."""

from pathlib import Path

price = int(Path("price").read_text())
quantity = int(Path("quantity").read_text())
if price < 1 or quantity < 1 or price * quantity > 10:
    raise SystemExit("order outside approved range")
print(price * quantity)
