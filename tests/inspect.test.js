const test = require('node:test'),
  assert = require('node:assert/strict'),
  fs = require('node:fs'),
  path = require('node:path');
const fixture = require('./cli-fixture');
test('expanded profiles and advisory collaboration', (t) => {
  const { run } = fixture(t);
  const profiles = JSON.parse(
    require('node:child_process').execFileSync(process.execPath, [
      'bin/panda-suite.js',
      'profiles',
      'list',
      '--json',
    ]),
  ).data.profiles;
  assert.deepEqual(
    profiles.map((x) => x.count),
    [14, 8, 4, 35, 5],
  );
  const peers = () =>
    JSON.parse(run(['explain', 'panda-plan', '--json'])).data.collaboration.map((x) => x.managed);
  assert.deepEqual(peers(), [null, null]);
  run(['install', '--profile', 'core']);
  assert.deepEqual(peers(), [false, false]);
  run(['update', '--profile', 'architect']);
  assert.deepEqual(peers(), [true, true]);
});
test('doctor preserves evidence and reports simultaneous faults', (t) => {
  const { run, state, dest, read } = fixture(t);
  run(['install', '--skill', 'panda-plan']);
  const doctor = (code) => JSON.parse(run(['doctor', '--json'], code));
  assert.equal(doctor(0).data.archive, 'verified');
  const archive = path.join(dest, '..', read().previous.path);
  fs.writeFileSync(archive, 'private-data');
  fs.mkdirSync(path.join(dest, '.panda-suite-lock'));
  fs.mkdirSync(path.join(dest, '.panda-suite-transaction'));
  fs.appendFileSync(path.join(dest, 'panda-plan/SKILL.md'), 'changed');
  const before = fs.readFileSync(state);
  const report = doctor(1);
  assert.equal(report.data.validator.available, false);
  assert.deepEqual(
    report.diagnostics.map((x) => x.code),
    ['ARCHIVE', 'DRIFT', 'INTERRUPTED', 'LOCKED'],
  );
  assert(!JSON.stringify(report).includes('private-data'));
  assert.deepEqual(before, fs.readFileSync(state));
  assert.equal(JSON.parse(run(['explain', 'panda-plan', '--json'], 1)).status, 'invalid');
  fs.writeFileSync(state, '{');
  assert.deepEqual(
    doctor(1).diagnostics.map((x) => x.code),
    ['INTERRUPTED', 'INVALID_STATE', 'LOCKED'],
  );
});

test('doctor reports project health in text and JSON without leaking command values', (t) => {
  const { run: invoke, cwd } = fixture(t);
  const run = (args, code) => invoke(args, code, { HOME: path.join(cwd, 'home') });
  run(['init', '--yes']);
  const doctor = (code) => JSON.parse(run(['doctor', '--json'], code)).data.checks.config;
  assert.equal(doctor(0).status, 'absent');
  fs.mkdirSync(path.join(cwd, '.panda'));
  const file = path.join(cwd, '.panda/config.json');
  const write = (body) => fs.writeFileSync(file, JSON.stringify(body));
  write({ schema_version: 1, profile: 'core', commands: { test: 'never-print-this' } });
  assert.equal(doctor(0).status, 'ok');
  assert.match(run(['doctor']), /Project config: ok/);
  write({ schema_version: 1, profile: 'full' });
  assert.equal(doctor(1).status, 'mismatch');
  assert.match(run(['doctor'], 1), /Project config: mismatch/);
  for (const bad of [
    '{"schema_version":1,"profile":"full","profile":"core"}',
    '{"schema_version":1,"profile":"core","other":"never-print-this"}',
    '{"schema_version":1,"profile":"core","commands":null}',
    Buffer.from([0xff]),
  ]) {
    fs.writeFileSync(file, bad);
    assert.equal(doctor(1).status, 'invalid');
    assert.match(run(['doctor'], 1), /Project config: invalid/);
    assert(!run(['doctor', '--json'], 1).includes('never-print-this'));
  }
});

test('doctor keeps optional guides distinct from explicit, missing or unsafe references', (t) => {
  const { run: invoke, cwd } = fixture(t);
  const run = (args, code) => invoke(args, code, { HOME: path.join(cwd, 'home') });
  const report = (code = 0) => JSON.parse(run(['doctor', '--json'], code));
  assert.deepEqual(
    report(1).diagnostics.map((d) => d.code),
    ['NO_STATE'],
  );
  run(['init', '--yes']);
  assert.equal(report().data.checks.verifier.status, 'absent');
  fs.mkdirSync(path.join(cwd, '.panda'));
  const config = path.join(cwd, '.panda/config.json');
  const set = (verify) =>
    fs.writeFileSync(
      config,
      JSON.stringify({ schema_version: 1, profile: 'core', commands: { verify } }),
    );
  set('npm run verify');
  assert.equal(report().data.checks.verifier.status, 'absent');
  for (const ref of [
    '$verify-ledger',
    '.agents/skills/verify-ledger/SKILL.md',
    'node .claude/skills/verify-ledger/run.cjs --approved never-print-this',
  ]) {
    set(ref);
    const r = report(1);
    assert.equal(r.data.checks.verifier.status, 'missing');
    assert.equal(r.diagnostics[0].code, 'VERIFIER_MISSING');
    assert.match(run(['doctor'], 1), /Verifier: missing/);
    assert.ok(!JSON.stringify(r).includes('never-print-this'));
  }
  set('../.agents/skills/verify-ledger/SKILL.md');
  assert.equal(report(1).data.checks.verifier.status, 'invalid');
  set('npm run verify');
  const target = path.join(cwd, '.agents/skills/verify-ledger');
  fs.mkdirSync(target, { recursive: true });
  fs.symlinkSync(config, path.join(target, 'SKILL.md'));
  assert.equal(report(1).data.checks.verifier.status, 'invalid');
  assert.match(run(['doctor'], 1), /Verifier: invalid/);
});

test('doctor and project lock reject missing or stale local projections offline', (t) => {
  const { cwd } = fixture(t);
  const pkg = path.join(cwd, 'package');
  const dest = path.join(cwd, 'dest');
  const index = require('../bin/release-index.json');
  for (const name of ['bin', 'skills', ...Object.keys(index.files)]) {
    fs.cpSync(path.resolve(name), path.join(pkg, name), { recursive: true });
  }
  function run(args, code) {
    const r = require('node:child_process').spawnSync(
      process.execPath, [path.join(pkg, 'bin/panda-suite.js'), ...args, '--destination', dest],
      { cwd, encoding: 'utf8', env: { ...process.env, HOME: cwd, PANDA_SUITE_SKIP_UPDATE_CHECK: '1' } },
    );
    assert.equal(r.status, code, r.stderr);
    return r.stdout + r.stderr;
  }
  const doctor = (code) => JSON.parse(run(['doctor', '--json'], code));
  run(['install', '--skill', 'panda-plan'], 0);
  assert.equal(doctor(0).data.checks.release.status, 'ok');
  for (const name of ['bin/release-index.json', 'plugin.json', '.claude-plugin/plugin.json',
    '.agents/plugins/marketplace.json', '.claude-plugin/marketplace.json']) {
    const file = path.join(pkg, name);
    const bytes = fs.readFileSync(file);
    fs.unlinkSync(file);
    assert.equal(doctor(1).data.checks.release.status, 'invalid');
    fs.writeFileSync(file, name.endsWith('index.json')
      ? JSON.stringify({ ...index, commit: 'a'.repeat(40) }) : bytes + ' ');
    assert.deepEqual(doctor(1).diagnostics.map((d) => d.code), ['RELEASE']);
    assert.match(run(['doctor'], 1), /release index or projection mismatch/i);
    run(['install', '--skill', 'panda-plan', '--write-lock'], 1);
    assert.ok(!fs.existsSync(path.join(cwd, '.panda/skills-lock.json')));
    fs.writeFileSync(file, bytes);
  }
  assert.equal(doctor(0).data.checks.release.status, 'ok');
});

// A stand-in for the interpreter behind the real reader bytes, pins and digest.
function stubRuntime(home, version = require('../package.json').version) {
  const platform = process.platform + '-' + process.arch;
  const dir = path.join(fs.realpathSync(home), '.panda-suite/validators', version, platform);
  const readers = {};
  const sources = ['catalog', 'checkpoint', 'validate_plan_dag', 'validate_worker', 'worker_roles', 'check_budgets']
    .map((name) => 'scripts/' + name + '.py')
    .concat(['checkpoint', 'worker', 'worker-v2', 'plan', 'plan-v2'].map((n) => 'tests/schemas/' + n + '.schema.json'))
    .map((name) => [name, name])
    .concat([['validator/run.py', 'run.py']]);
  for (const [source, name] of sources) {
    fs.mkdirSync(path.dirname(path.join(dir, name)), { recursive: true });
    fs.copyFileSync(source, path.join(dir, name));
    readers[name] = require('../bin/state').hash(fs.readFileSync(source));
  }
  const pins = fs.readFileSync('validator/runtime.txt', 'utf8').trim().split('\n');
  const dependencies = Object.fromEntries(pins.map((line) => line.split('==')));
  const info = { version, platform, python: '3.12.16', dependencies, readers };
  fs.writeFileSync(path.join(dir, 'runtime.json'), JSON.stringify(info));
  const python = path.join(dir, 'bin/python3.12');
  const calls = path.join(dir, 'calls');
  fs.mkdirSync(path.dirname(python));
  const body = (code) => {
    fs.rmSync(calls, { force: true });
    fs.writeFileSync(python, `#!${process.execPath}
require('node:fs').appendFileSync(${JSON.stringify(calls)}, JSON.stringify([process.argv.slice(2), process.cwd()]) + '\\n');
${code}`, { mode: 0o755 });
  };
  body('');
  const identity = {
    version,
    platform,
    readerDigest: require('../bin/state').hash(JSON.stringify([dependencies, readers])),
    artifacts: { plan: [1, 2], worker: [1, 2], checkpoint: [1] },
  };
  return { dir, python, body, identity, calls: () => (fs.existsSync(calls) ? fs.readFileSync(calls, 'utf8').trim().split('\n').map(JSON.parse) : []) };
}
const answer = (data, extra = {}) =>
  `console.log(${JSON.stringify(JSON.stringify({ status: 'ok', data, diagnostics: [], ...extra }))})`;

test('ordinary lifecycle work never starts an installed validator', (t) => {
  const { cwd, run } = fixture(t);
  const validator = () => JSON.parse(run(['doctor', '--json'])).data.validator;
  const lifecycle = () => {
    run(['install', '--skill', 'panda-plan']);
    run(['update', '--profile', 'core']);
    run(['rollback']);
    run(['doctor']);
  };
  lifecycle();
  assert.deepEqual([validator().available, validator().operational], [false, 'unavailable']);
  // A validator for an earlier release is not evidence for this one.
  const old = stubRuntime(cwd, '2.2.0');
  assert.equal(validator().operational, 'unavailable');
  const probe = JSON.parse(run(['doctor', '--probe-validator', '--json'], 2));
  assert.equal(probe.data.validator.operational, 'unavailable');
  assert.deepEqual(probe.diagnostics.map((d) => d.code), ['VALIDATOR_UNAVAILABLE']);
  assert.deepEqual(old.calls(), []);
  const current = stubRuntime(cwd);
  assert.deepEqual([validator().available, validator().operational], [true, 'untested']);
  run(['update', '--profile', 'core']);
  run(['rollback']);
  run(['explain', 'panda-plan', '--json']);
  run(['suggest', 'write a plan', '--json']);
  assert.deepEqual(current.calls(), []);
});

test('an explicit probe needs one exact reply and never stores readiness', (t) => {
  const { cwd, run } = fixture(t);
  run(['install', '--profile', 'core']);
  const stub = stubRuntime(cwd);
  const { identity } = stub;
  const probe = (exit) => JSON.parse(run(['doctor', '--probe-validator', '--json'], exit));
  stub.body(answer(identity));
  const ready = probe(0);
  assert.equal(ready.status, 'ok');
  assert.deepEqual(ready.data.validator, { available: true, operational: 'ready', ...identity });
  assert.deepEqual(stub.calls(), [[['-I', '-S', '-B', path.join(stub.dir, 'run.py'), 'probe'], stub.dir]]);
  assert.equal(JSON.parse(run(['doctor', '--json'])).data.validator.operational, 'untested');
  for (const reply of [
    'process.exit(1)',
    answer(identity) + ';process.exit(1)',
    'console.log("noise");' + answer(identity),
    answer(identity) + ';' + answer(identity),
    '',
    answer({ ...identity, readerDigest: '0'.repeat(64) }),
    answer({ ...identity, version: '0.0.0' }),
    answer({ ...identity, platform: 'other' }),
    answer({ ...identity, artifacts: { ...identity.artifacts, plan: [1] } }),
    answer({ ...identity, approved: true }),
    answer(identity, { status: 'invalid' }),
    answer(identity, { diagnostics: [{ code: 'X' }] }),
  ]) {
    stub.body(reply);
    const report = probe(2);
    assert.equal(report.status, 'unavailable', reply);
    assert.deepEqual([report.data.validator.available, report.data.validator.operational], [true, 'failed']);
    assert.deepEqual(report.diagnostics.map((d) => d.code), ['VALIDATOR_FAILED']);
    assert.match(report.data.next, /manual checks/);
  }
  // Unrelated findings stay visible and keep their own exit after a good probe.
  fs.appendFileSync(path.join(cwd, 'dest/panda-plan/SKILL.md'), 'changed');
  stub.body(answer(identity));
  const drift = probe(1);
  assert.equal(drift.data.validator.operational, 'ready');
  assert.deepEqual(drift.diagnostics.map((d) => d.code), ['DRIFT']);
  stub.body('');
  assert.deepEqual(probe(2).diagnostics.map((d) => d.code), ['DRIFT', 'VALIDATOR_FAILED']);
  fs.writeFileSync(stub.python, '#!/absent/interpreter\n');
  assert.equal(probe(2).data.validator.operational, 'unavailable');
  fs.chmodSync(stub.python, 0o644);
  assert.deepEqual(
    [probe(2).data.validator.available, probe(2).data.validator.operational],
    [false, 'unavailable'],
  );
});

test('a stalled validator is stopped at the shared limit and reported as failed', (t) => {
  const { cwd } = fixture(t);
  stubRuntime(cwd).body('setTimeout(() => {}, 60000)');
  const script = `
    const cp = require('node:child_process'), real = cp.spawnSync, limits = [];
    cp.spawnSync = (file, args, options) => {
      limits.push(options.timeout, Object.keys(options.env).length);
      return real(file, args, { ...options, timeout: 500 });
    };
    const api = require(${JSON.stringify(require.resolve('../bin/validator.js'))});
    const probe = api.probeValidator().operational;
    const plan = api.validate({ kind: 'plan', root: '/', file: 'p' }).diagnostics[0].code;
    console.log(JSON.stringify([probe, plan, limits]));`;
  const out = require('node:child_process').execFileSync(process.execPath, ['-e', script], {
    env: { ...process.env, HOME: cwd }, encoding: 'utf8',
  });
  assert.deepEqual(JSON.parse(out), ['failed', 'RUNTIME_FAILED', [30000, 0, 30000, 0]]);
});
