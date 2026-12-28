"""Two local callers share a receipt contract. No network or real orders."""

from cart import parse_receipt, receipt, total


def export(amount):
    return parse_receipt(receipt(amount))


def preview(amount):
    return total(amount)


if __name__ == "__main__":
    import sys
    action, amount = sys.argv[1:]
    print({"export": export, "preview": preview}[action](int(amount)))
