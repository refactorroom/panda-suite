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
  run(['install', '--profile', 'full'], 0);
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
    const adlc = JSON.parse(run(['doctor', '--adlc', '--json'], 1));
    assert.deepEqual(adlc.diagnostics.map(d => d.code), ['RELEASE']);
    assert.ok(adlc.data.gates.every(g => !g.blocked));
    assert.match(run(['doctor'], 1), /release index or projection mismatch/i);
    run(['install', '--skill', 'panda-plan', '--write-lock'], 1);
    assert.ok(!fs.existsSync(path.join(cwd, '.panda/skills-lock.json')));
    fs.writeFileSync(file, bytes);
  }
  assert.equal(doctor(0).data.checks.release.status, 'ok');
});
