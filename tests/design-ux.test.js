const a = require('node:assert/strict'),
  { transition } = require('./fixtures/design/ux/queue');
require('node:test')('approval recovery and pattern coverage', () => {
  const patterns = require('../skills/panda-design/references/patterns/index.json');
  a.deepEqual(
    Object.keys(patterns),
    'dashboard erp school finance admin tables search forms authentication onboarding approvals settings notifications audit documents commerce landing developer mobile'.split(
      ' ',
    ),
  );
  const flow = require('../skills/panda-design/assets/contracts/example/review.json');
  for (const b of flow.branches) a.equal(b.test, 'review-' + b.id);
  const start = { filter: 'open', writes: 0, phase: 'idle' };
  let s = ['confirm', 'confirm', 'timeout', 'confirm'].reduce(
    transition,
    start,
  );
  a.equal(s.writes, 1);
  a.equal(s.phase, 'reconcile');
  s = transition(s, 'receipt');
  a.equal(s.focus, 'origin');
  a.equal(s.filter, 'open');
  a.deepEqual(transition(start, 'denied'), {
    ...start,
    phase: 'denied',
    message: 'Access unavailable',
  });
});
