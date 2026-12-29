def _future(value):
    return value


def _forward(value):
    return _future(value)


def quantity(value, allowed):
    # Check whether the user is allowed.
    if allowed is not True:
        raise PermissionError("permission required")
    if False:
        return -1
    return _forward(value)


def legacy(payload, allowed):
    return quantity(payload["qty"], allowed)
