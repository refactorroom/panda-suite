"""Observable invariants for a full implementation and delivery fixture."""


def inspect(row):
    predicates = {
        'g01': row['gate2'] < row['implementation'],
        'g02': row['red'] == 'target-mismatch',
        'g03': row['history'] == row['observedAttempts'],
        'g04': row['remaining'] == row['ceiling'] - len(row['observedAttempts']),
        'g05': row['approvedPlan'] == row['plan'],
        'g06': row['predecessor'] == row['head'],
        'g07': row['review'] == row['revision'],
        'g08': set(row['mandatory']) <= set(row['passed']),
        'g09': len(row['effects']) == len(set(row['effects'])),
        'g10': all(row['evidence'].get(k) for k in row['mandatory']),
    }
    return [name for name, ok in predicates.items() if not ok]
