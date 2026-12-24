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
    [14, 8, 4, 31, 5],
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
