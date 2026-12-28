'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync, execFileSync } = require('node:child_process');
const fixture = require('./cli-fixture');
const sample = path.join(__dirname, 'fixtures/verify-app');
const folder = '.agents/skills';
const target = folder + '/verify-ledger';
const rename = ['--rename', '/report', '/summary'];
const service = fs.readFileSync(path.join(sample, 'server.cjs'), 'utf8');
const moved = service.replace("req.url === '/report'", "req.url === '/summary'");
const failure = service.replace("if (req.url === '/report')", 'if (false)');
const feature = JSON.parse(fs.readFileSync(path.join(sample, 'features.json')))[1];

function project(t, source = service, promise = feature, packed = false, manifest = true) {
  const root = fs.realpathSync(fixture(t).cwd);
  const cwd = path.join(root, 'app');
  fs.cpSync(sample, cwd, { recursive: true });
  if (!manifest)
    fs.renameSync(path.join(cwd, 'package.json'), path.join(root, 'saved-package.json'));
  const env = { ...process.env, HOME: root, TMPDIR: root, PANDA_SUITE_SKIP_UPDATE_CHECK: '1' };
  let pkg = path.resolve(__dirname, '..');
  if (packed) {
    const [pack] = JSON.parse(
      execFileSync('npm', [
        'pack',
        '--offline',
        '--ignore-scripts',
        '--json',
        '--pack-destination',
        root,
      ]),
    );
    execFileSync('tar', ['-xf', path.join(root, pack.filename), '-C', root]);
    pkg = path.join(root, 'package');
  }
  const cli = path.join(pkg, 'bin/panda-suite.js');
  const dest = path.join(cwd, folder);
  const skill = 'panda-verify-bootstrap';
  function run(script, args, exit = 0, input) {
    const result = spawnSync(process.execPath, [script, ...args], {
      cwd,
      env,
      input,
      encoding: 'utf8',
    });
    assert.equal(result.status, exit, result.stdout + result.stderr);
    return result.stdout ? JSON.parse(result.stdout) : result.stderr;
  }
  const scripts = path.join(packed ? dest : path.join(pkg, 'skills'), skill, 'scripts');
  if (packed) {
    const r = spawnSync(
      process.execPath,
      [cli, 'install', '--skill', skill, '--destination', dest],
      { cwd, env, encoding: 'utf8' },
    );
    assert.equal(r.status, 0, r.stderr);
  }
  const replace = (code) => fs.writeFileSync(path.join(cwd, 'server.cjs'), code);
  replace(source);
  const generate = (args) =>
    run(path.join(scripts, 'bootstrap.cjs'), args, 0, JSON.stringify([promise]));
  const proposal = generate(['preview', 'ledger']);
  generate(['apply', 'ledger', folder, proposal.digest]);
  const drift = (args, exit) => run(path.join(scripts, 'drift.cjs'), args, exit);
  const preview = (options = [], exit) =>
    drift(['preview', 'ledger', folder, 'report', ...options], exit);
  const replay = (p, options = [], exit = 0) =>
    drift(['replay', p.digest, 'ledger', folder, 'report', ...options], exit);
  const doctor = (exit = 0, destination = dest) =>
    run(cli, ['doctor', '--destination', destination, '--json'], exit);
  function manage(...args) {
    execFileSync(process.execPath, [cli, ...args, '--destination', dest], { cwd, env });
  }
  return { cwd, replace, preview, replay, doctor, manage };
}

function checked(t, result, status) {
  const [meta, record] = result.evidence;
  assert.equal(record.httpStatus, status);
  assert.equal(record.probe, 'ready');
  assert.equal(record.processes.length, 1);
  const [server] = record.processes;
  assert.ok(server.exited && server.code === 0);
  const file = path.join(meta.evidence, 'report.json');
  const worker = Number(fs.readFileSync(file + '.worker'));
  assert.deepEqual(JSON.parse(fs.readFileSync(file + '.exit')), { pid: worker, code: 0 });
  for (const pid of [server.pid, worker])
    assert.throws(() => process.kill(pid, 0), { code: 'ESRCH' });
  if (status === 200) assert.deepEqual(JSON.parse(fs.readFileSync(file)), { reads: 1 });
  t.diagnostic(
    JSON.stringify({
      status,
      revision: meta.revision,
      worker,
      exited: true,
      output: record.output,
      state: record.state,
    }),
  );
}

test('packed doctor checks the guide, map and revision as data without booting code', (t) => {
  const app = project(t, service, feature, true);
  const status = (code) => app.doctor(code).data.checks.verifier.status;
  assert.equal(status(0), 'ok');
  const original = app.preview();
  app.manage('update', '--profile', 'core');
  app.manage('rollback');
  assert.equal(status(0), 'ok');
  assert.deepEqual(app.preview(), original);
  const marker = path.join(app.cwd, 'started');
  const trap = "require('node:fs').writeFileSync(" + JSON.stringify(marker) + ",'started');";
  app.replace(trap + service);
  assert.equal(status(1), 'stale');
  const p = app.preview();
  assert.deepEqual(p.changed, ['server.cjs']);
  app.replace(service);
  assert.match(app.replay(p, [], 2), /Review current/);
  for (const [file, edit] of [
    [
      'SKILL.md',
      (data) => data.replace('disable-model-invocation: true', 'disable-model-invocation: false'),
    ],
    ['run.cjs', () => trap],
    ['references/feature-map.json', (data) => data.replace('server.cjs', '../server.cjs')],
    [
      'references/feature-map.json',
      (data) => data.replace('"schema_version":', '"schema_version":1,"schema_version":'),
    ],
  ]) {
    const full = path.join(app.cwd, target, file);
    const raw = fs.readFileSync(full, 'utf8');
    fs.writeFileSync(full, edit(raw));
    assert.equal(status(1), 'invalid');
    fs.writeFileSync(full, raw);
  }
  assert.equal(status(0), 'ok');
  const alternate = path.join(app.cwd, '.claude/skills');
  const absent = app.doctor(1, alternate);
  assert.equal(absent.data.checks.verifier.status, 'ok');
  assert.deepEqual(
    absent.diagnostics.map((d) => d.code),
    ['NO_STATE'],
  );
  assert.ok(!fs.existsSync(marker));
});

test('a documented move preserves the original failure across authorized maintenance', (t) => {
  const app = project(t, service, feature, true);
  app.replace(moved);
  const preview = app.preview(rename);
  assert.notEqual(preview.before, preview.revision);
  assert.match(app.replay(preview, [], 2), /Review current/);
  assert.match(app.preview(['--rename', '/another', '/summary'], 2), /reviewed HTTP rename/);
  const result = app.replay(preview, rename, 1);
  assert.deepEqual(result.issues, ['stale-guidance']);
  checked(t, result.first, 503);
  checked(t, result.successor, 200);
  assert.equal(result.successor.status, 'pass');
  const evidence = path.join(app.cwd, '..', 'original.json');
  fs.writeFileSync(evidence, JSON.stringify(result), { flag: 'wx' });
  const updated = { ...feature, action: '/summary' };
  const options = ['--promise', result.promise];
  const repaired = project(t, moved, updated);
  const next = repaired.replay(repaired.preview(options), options);
  assert.deepEqual(next.issues, []);
  assert.equal(next.promise, result.promise);
  assert.equal(next.revision, result.revision);
  checked(t, next.first, 200);
  const weakened = project(t, moved, { ...updated, state: {} });
  assert.match(weakened.preview(options, 2), /promise changed/);
  assert.deepEqual(JSON.parse(fs.readFileSync(evidence)), result);
});

test('a promised HTTP failure remains a regression with or without a move', (t) => {
  const app = project(t);
  app.replace(failure);
  const broken = app.replay(app.preview(), [], 1);
  assert.deepEqual(broken.issues, ['regression']);
  checked(t, broken.first, 503);
  const both = app.replay(app.preview(rename), rename, 1);
  assert.deepEqual(both.issues, ['stale-guidance', 'regression']);
  checked(t, both.first, 503);
  checked(t, both.successor, 503);
});

test('missing dependency before readiness is inconclusive and leaves no child', (t) => {
  const app = project(t);
  app.replace("require('./absent-dependency.cjs');\n" + service);
  const result = app.replay(app.preview(), [], 2);
  assert.deepEqual(result.issues, ['inconclusive']);
  const [child] = result.first.evidence[1].processes;
  assert.ok(child.exited && child.code !== 0);
  assert.throws(() => process.kill(child.pid, 0), { code: 'ESRCH' });
  assert.match(result.first.failure, /before readiness/);
});

test('matching output cannot hide a wrong persisted state after a revision change', (t) => {
  const app = project(t);
  app.replace(service.replace('reads: 1', 'reads: 2'));
  const result = app.replay(app.preview(), [], 1);
  assert.deepEqual(result.issues, ['regression']);
  assert.equal(result.first.evidence[1].output, 'report 1');
  assert.deepEqual(result.first.evidence[1].state, { reads: 2 });
  assert.match(result.first.failure, /persisted state/);
});

test('cancellation during teardown preserves the failed request and prevents the successor', (t) => {
  const app = project(t);
  // This fixture is forked by the disposable replay process. Signal its IPC
  // parent while that process waits for the owned server to stop.
  app.replace(
    moved.replace(
      '    server.close();',
      "    if (process.connected) process.kill(process.ppid,'SIGINT');\n    server.close();",
    ),
  );
  const result = app.replay(app.preview(rename), rename, 2);
  assert.deepEqual(result.issues, ['stale-guidance', 'inconclusive']);
  assert.equal(result.first.failure, 'Cancelled');
  checked(t, result.first, 503);
  assert.ok(!Object.hasOwn(result, 'successor'));
});

test('optional manifest additions and removals reopen the same promise', (t) => {
  for (const present of [true, false]) {
    const app = project(t, service, feature, false, present);
    const file = path.join(app.cwd, 'package.json');
    const saved = path.join(app.cwd, '..', 'saved-package.json');
    if (present) fs.renameSync(file, saved);
    else fs.renameSync(saved, file);
    const p = app.preview();
    assert.deepEqual(p.changed, ['package.json']);
    assert.notEqual(p.before, p.revision);
    assert.equal(app.doctor(1).data.checks.verifier.status, 'stale');
    const result = app.replay(p);
    assert.deepEqual(result.issues, []);
    checked(t, result.first, 200);
  }
});

test('doctor compares the configured run digest without printing it', (t) => {
  const app = project(t);
  const guide = fs.readFileSync(path.join(app.cwd, target, 'SKILL.md'), 'utf8');
  const command = guide.match(/^    (node .+)$/m)[1];
  fs.mkdirSync(path.join(app.cwd, '.panda'));
  function inspect(verify) {
    fs.writeFileSync(
      path.join(app.cwd, '.panda/config.json'),
      JSON.stringify({ schema_version: 1, profile: 'core', commands: { verify } }),
    );
    return app.doctor(1);
  }
  assert.equal(inspect(command).data.checks.verifier.status, 'ok');
  const old = 'f'.repeat(64);
  const report = inspect(command.replace(/[0-9a-f]{64}$/, old));
  assert.equal(report.data.checks.verifier.status, 'stale');
  assert.ok(!JSON.stringify(report).includes(old));
});

test('installed drift replay requires matching state before and after clean shutdown', (t) => {
  const app = project(t, service, feature, true);
  for (const effect of ["fs.writeFileSync(file, JSON.stringify({ reads: 2 }))", 'fs.unlinkSync(file)']) {
    app.replace(service.replace('server.close();', `${effect}; server.close();`));
    const result = app.replay(app.preview(), [], 1);
    assert.deepEqual(result.issues, ['regression']);
    assert.equal(result.first.status, 'failed');
    assert.equal(result.first.evidence[1].processes[0].code, 0);
    assert.match(result.first.failure, /persisted state/);
  }
  app.replace(service);
  const stable = app.replay(app.preview());
  assert.deepEqual(stable.issues, []);
  checked(t, stable.first, 200);
});

test('a clean final value cannot hide a wrong action, changed source or failed teardown', (t) => {
  const app = project(t);
  const repaired = service.replace('reads: 1', 'reads: 2').replace(
    'server.close();',
    'fs.writeFileSync(file, JSON.stringify({ reads: 1 })); server.close();',
  );
  app.replace(repaired);
  const wrong = app.replay(app.preview(), [], 1);
  assert.deepEqual(wrong.issues, ['regression']);
  assert.deepEqual(wrong.first.evidence[1].state, { reads: 2 });
  checked(t, wrong.first, 200);

  for (const effect of ["fs.appendFileSync(__filename, ' ')", 'process.exitCode = 9']) {
    app.replace(service.replace('server.close();', `${effect}; server.close();`));
    const result = app.replay(app.preview(), [], 2);
    assert.deepEqual(result.issues, ['inconclusive']);
    assert.equal(result.first.status, 'inconclusive');
    assert.match(result.first.failure, /revision changed|Unconfirmed clean exit/);
  }
});
