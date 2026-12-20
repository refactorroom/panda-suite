def page(rows, limit):
    size = limit or 10
    return rows[:size]
