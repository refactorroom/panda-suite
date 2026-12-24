const test = require('node:test'),
  assert = require('node:assert/strict');
const fs = require('node:fs'),
  path = require('node:path'),
  os = require('node:os');
const { execFileSync, spawnSync } = require('node:child_process');
test('offline packed CLI validates without a system Python', (t) => {
  const tmp = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'validator-')));
  t.after(() => fs.rmSync(tmp, { recursive: true, force: true }));
  const env = { HOME: tmp, PATH: '/no-system-tools' };
  const [pack] = JSON.parse(
    execFileSync('npm', [
      'pack',
      '--offline',
      '--ignore-scripts',
      '--json',
      '--pack-destination',
      tmp,
    ]),
  );
  execFileSync('tar', ['-xf', path.join(tmp, pack.filename), '-C', tmp]);
  const cli = path.join(tmp, 'package/bin/panda-suite.js');
  let report;
  function run(args, exit) {
    const r = spawnSync(process.execPath, [cli, 'validate', ...args, '--root', tmp, '--json'], {
      cwd: tmp,
      env,
      encoding: 'utf8',
    });
    assert.equal(r.status, exit, r.stdout + r.stderr);
    report = JSON.parse(r.stdout);
    return report.status;
  }
  const plan = ['plan', 'plan.md'];
  assert.equal(run(plan, 2), 'unavailable');
  execFileSync(
    process.execPath,
    [cli, 'install', '--profile', 'core', '--destination', path.join(tmp, 'installed')],
    { cwd: tmp, env },
  );
  if (!process.env.PANDA_VALIDATOR_BUILD) {
    t.diagnostic('No packaged runtime supplied. Only absent-component and Node-only checks ran.');
    return;
  }
  const bundle = path.join(
    tmp,
    '.panda-suite',
    'validators',
    require('../package.json').version,
    process.platform + '-' + process.arch,
  );
  fs.cpSync(process.env.PANDA_VALIDATOR_BUILD, bundle, { recursive: true });
  const write = (name, data) =>
    fs.writeFileSync(path.join(tmp, name), typeof data === 'string' ? data : JSON.stringify(data));
  write('scripts.py', 'raise Exception("must not load")');
  write('plan.md', 'ordinary');
  assert.equal(run(plan, 0), 'legacy_sequential');
  assert.equal(run(['plan', 'absent'], 2), 'error');
  assert.equal(run(['plan', '../absent'], 1), 'invalid');
  write('plan.md', '## Task graph\ninvalid');
  assert.equal(run(plan, 1), 'invalid');
  const graph = require('./fixtures/plans/diamond.json');
  const md =
    graph.tasks
      .map((t) => '- [ ] ' + t.id + ' — ' + t.title + '\n  ' + t.acceptance[0])
      .join('\n') +
    '\n## Task graph\n```json\n' +
    JSON.stringify(graph) +
    '\n```';
  write('plan.md', md.replace('Check a', 'Check another'));
  assert.equal(run(plan, 1), 'invalid');
  assert.equal(report.diagnostics[0].task, 'T1');
  assert.match(report.diagnostics[0].message, /checkbox title/);
  write('plan.md', md.replace('"verify_cmd":"check a"', '"verify_cmd":null'));
  assert.equal(run(plan, 1), 'invalid');
  assert.equal(report.diagnostics[0].task, 'T1');
  assert.match(report.diagnostics[0].message, /Manual action/);
  write('plan.md', md);
  assert.equal(run(plan, 0), 'ok');
  fs.mkdirSync(path.join(tmp, 'nested'));
  write('nested/plan.md', md);
  assert.equal(run(['plan', 'nested/plan.md'], 0), 'ok');
  const snapshot = {
    ...require('./fixtures/checkpoints/partial.json'),
    snapshot_id: 'snapshot',
    plan_hash: require('node:crypto').createHash('sha256').update(md).digest('hex'),
  };
  const checkpoint = ['checkpoint', 'state.json', '--plan', 'plan.md'];
  write('state.json', snapshot);
  assert.equal(run(checkpoint, 0), 'ok');
  fs.symlinkSync(tmp, path.join(tmp, 'src'));
  assert.equal(run(['plan', 'nested/plan.md'], 1), 'invalid');
  assert.equal(run(checkpoint, 1), 'invalid');
  fs.unlinkSync(path.join(tmp, 'src'));
  write('state.json', { ...snapshot, plan_hash: '0'.repeat(64) });
  assert.equal(run(checkpoint, 1), 'invalid');
  const worker = ['worker', 'brief.json', '--parent', 'parent.json'];
  const brief = JSON.parse(
    fs.readFileSync('contracts/worker-contract.md', 'utf8').split('```json')[1].split('```')[0],
  );
  write('parent.json', { ...brief, step_worker: false, final_reviewer: false });
  write('brief.json', brief);
  assert.equal(run(worker, 0), 'ok');
  write('brief.json', JSON.stringify(brief).padEnd(2000));
  assert.equal(run(worker, 0), 'ok');
  write('brief.json', JSON.stringify(brief).padEnd(2001));
  assert.equal(run(worker, 1), 'invalid');
  write('brief.json', { ...brief, access: 'write', owns_paths: brief.read_paths });
  assert.equal(run(worker, 1), 'invalid');
  assert(!fs.existsSync(path.join(tmp, 'untrusted')));
  fs.writeFileSync(path.join(bundle, 'runtime.json'), '{}');
  assert.equal(run(plan, 2), 'unavailable');
});
