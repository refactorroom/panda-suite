exports.sample = ({ digest, criteria, evaluator }) => ({
  version: '1.0',
  digest,
  evaluator,
  revision: 'demo-1',
  environment: 'synthetic',
  results: criteria.map(({ id }) => ({
    id,
    status: 'pass',
    observed: 'fixture satisfied',
    evidence: 'fixture/' + id,
    reviewer: 'synthetic',
    command: 'fixture',
    exit: 0,
    baseline: 'review-v1',
    masks: 'none',
    tolerance: '0px',
  })),
});
