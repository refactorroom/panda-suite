def label(value):
    return value.strip()


def page(value):
    return label(value)


def submit(raw, store):
    if not raw.isdecimal():
        raise ValueError("invalid quantity")
    store["quantity"] = int(raw)
    store["ready"] = True


def retry(raw, store):
    if not raw.isdecimal():
        raise ValueError("invalid quantity")
    store["quantity"] = int(raw)
