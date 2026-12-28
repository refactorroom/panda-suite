const a = require('node:assert/strict'),
  test = require('node:test'),
  { fixture } = require('./fixtures/design/contract/cli');
const { sample } = require('./fixtures/design/evaluation/sample');
test('evidence, critical failures and completeness', (t) => {
  const { run, write, read } = fixture(t);
  const manifest = run(),
    fresh = () => sample(manifest);
  function check(fn, code) {
    const e = fresh();
    fn(e);
    write('evidence.json', e);
    return run('evaluate', code);
  }
  a.equal(check(() => {}, 0).score, 100);
  check((e) => e.results.pop(), 3);
  check((e) => e.results.push(e.results[0]), 2);
  check((e) => (e.revision = 'old'), 3);
  check((e) => e.results.forEach((r) => delete r.reviewer), 3);
  check((e) => e.results.forEach((r) => (r.baseline = 'old')), 3);
  for (const severity of [
    'inaccessible',
    'broken-action',
    'data-loss',
    'viewport',
    'runtime',
    'unauthorized',
    'feedback',
    'major',
  ])
    check(
      (e) =>
        Object.assign(
          severity === 'major'
            ? e.results[0]
            : e.results.find((r) => r.id === 'review/performance'),
          {
            status: 'fail',
            severity,
            remediation: 'fix',
          },
        ),
      1,
    );
  const missing = check(
    (e) =>
      Object.assign(
        e.results.find((r) => r.id === 'review/maintainability'),
        {
          status: 'fail',
          severity: 'minor',
          remediation: 'refactor',
          reviewer: undefined,
        },
      ),
    3,
  );
  a.equal(missing.findings.at(-1).status, 'unverified');
  check((e) => (e.results[0].id = 'unknown'), 2);
  const c = read('contract.json');
  c.exceptions = [
    {
      scope: 'DataTable',
      rule: 'performance',
      approval: 'ticket',
      reason: 'demo',
      expires: '2001-01-01',
    },
  ];
  write('contract.json', c);
  const e = sample(run());
  e.results.find((x) => x.id === 'DataTable/performance').status = 'excluded';
  write('evidence.json', e);
  run('evaluate', 3);
});
test('thresholds and repair stops', async (t) => {
  const {dest, run} = require('./cli-fixture')(t);
  run(['install', '--skill', 'panda-design']);
  const { decision, repair } = await import(dest + '/panda-design/scripts/evaluate.mjs');
  a.equal(decision(85, 85, false, false), 0);
  a.equal(decision(84.99, 85, false, false), 1);
  a.equal(decision(99, 85, true, false), 1);
  a.equal(decision(null, 85, false, true), 3);
  const f = (id) => ({
    verdict: 'fail',
    scope: 'suite',
    quality: { max_repair_iterations: 3 },
    evidenceCurrent: true,
    findings: [
      { id, status: 'fail', severity: 'major', verification: 'recorded' },
    ],
  });
  a.equal(repair([f(1)], 0), false);
  a.equal(repair([f(1)], 3), true);
  a.equal(repair([f(1), , f(2)], 3), false);
  a.equal(repair([f(1), f(1)], 3), false);
  a.equal(repair([1, 2, 3, 4].map(f), 3), false);
  const bad = f(2);
  bad.findings[0].severity = 'runtime';
  a.equal(repair([f(1), bad], 3), false);
  for (const history of [[f(1), bad, f(3)], [f(1), f(1), f(2)]])
    a.deepEqual(history.map((_, i) => repair(history.slice(0, i + 1), 3)), [true, false, false]);
  a.equal(repair([1, 2, 3].map(f), 3), true);
  a.equal(repair([{ ...f(1), evidenceCurrent: false }, f(2)], 3), false);
  a.equal(repair([{ ...f(1), findings: undefined }], 3), false);
});
test('repair requires proof and a stable scope across revisions', async (t) => {
  const { repair } =
    await import('../skills/panda-design/scripts/evaluate.mjs');
  const { read, write, run } = fixture(t);
  function attempt(index, reviewer) {
    const e = sample(run());
    Object.assign(e.results[index], {
      status: 'fail',
      severity: 'major',
      remediation: 'fix',
      reviewer,
    });
    write('evidence.json', e);
    return run('evaluate', 1);
  }
  const missing = attempt(0);
  a.equal(repair([missing], 3), false);
  const base = attempt(0, 'owner');
  const c = read('contract.json');
  c.verification.revision = 'demo-2';
  write('contract.json', c);
  const e = sample(run());
  e.revision = 'demo-2';
  Object.assign(e.results[2], {
    status: 'fail',
    severity: 'major',
    remediation: 'fix',
  });
  write('evidence.json', e);
  const changed = run('evaluate', 1);
  a.equal(repair([base, changed], 3), true);
  c.verification.revision = 'demo-1';
  c.components = [];
  write('contract.json', c);
  a.equal(repair([base, attempt(2, 'owner')], 3), false);
});

test('seven subjects compare exact weighted fractions at the threshold', (t) => {
  const { read, write, run } = fixture(t);
  const c = read('contract.json');
  c.ux.flows = [];
  c.components = Array.from({ length: 7 }, (_, i) => {
    const name = 'table' + i + '.json';
    write(name, { ...read('DataTable.json'), id: 'table' + i });
    return name;
  });
  write('contract.json', c);
  for (const passes of [0, 1, 2]) {
    const evidence = sample(run());
    for (const row of evidence.results) {
      const [subject, category] = row.id.split('/');
      const count = { consistency: 2, performance: passes }[category] ?? 7;
      if (Number(subject.slice(5)) >= count)
        Object.assign(row, {
          status: 'fail',
          severity: 'minor',
          exit: 1,
          remediation: 'adjust',
        });
    }
    write('evidence.json', evidence);
    const report = run('evaluate', passes === 0 ? 1 : 0);
    a.equal(report.score, [84.29, 85, 85.71][passes]);
  }
});
