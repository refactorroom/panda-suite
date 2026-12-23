def fetch(ids, load, load_many):
    return [load(k) for k in ids]
