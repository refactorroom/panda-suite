def page(rows, limit):
    size = 10 if limit is None else limit
    return rows[:size]
