const test = require('node:test'),
  assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
test('usage failures have one structured response', () => {
  for (const args of [
    ['validate', 'worker', 'f', '--root', '/tmp'],
    ['profiles', 'other'],
    ['explain'],
    ['doctor', '--bad'],
    ['doctor', '--adlc', '--probe-validator'],
    ['doctor', '--probe-validator', '--probe-validator'],
    ['install', '--all', '--probe-validator'],
    ['validate', 'probe', 'f', '--root', '/tmp'],
    ['validate', 'checkpoint', 'file', '--root', 'relative', '--plan', 'p'],
    ['validate', 'plan', 'f', '--root', '/tmp', '--bindings', 'b'],
    ['validate', 'worker', 'f', '--root', '/tmp', '--parent', 'p', '--bindings', 'b'],
    ['validate', 'checkpoint', 'f', '--root', '/tmp', '--bindings', 'b'],
    ['validate', 'checkpoint', 'f', '--root', '/tmp', '--plan', 'p', '--bindings'],
    ['validate', 'checkpoint', 'f', '--root', '/tmp', '--plan', 'p', '--bindings', 'b', '--bindings', 'b'],
  ]) {
    const r = spawnSync(process.execPath, ['bin/panda-suite.js', ...args, '--json'], {
      encoding: 'utf8',
    });
    assert.equal(r.status, 2);
    assert.equal(JSON.parse(r.stdout).diagnostics[0].code, 'USAGE');
    assert.equal(r.stderr, '');
  }
});
test('a probe with the lifecycle check is a usage error in text mode too', () => {
  const r = spawnSync(process.execPath, ['bin/panda-suite.js', 'doctor', '--probe-validator', '--adlc'], {
    encoding: 'utf8',
  });
  assert.equal(r.status, 2);
  assert.equal(JSON.parse(r.stdout).diagnostics[0].code, 'USAGE');
});
