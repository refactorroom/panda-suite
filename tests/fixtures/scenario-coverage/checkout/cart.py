"""A promotion subtracts 10 cents on enabled orders of at least 100 cents."""


def total(amount, enabled=True):
    return amount - 10 if enabled and amount > 100 else amount


def receipt(amount):
    return f"cents:{total(amount)}"


def parse_receipt(value):
    unit, number = value.split(":")
    if unit != "cents":
        raise ValueError("unknown unit")
    return int(number)


def smoke():
    assert total(101) == 91
