const test = require('node:test'),
  assert = require('node:assert/strict');
const { spawnSync } = require('node:child_process');
test('usage failures have one structured response', () => {
  for (const args of [
    ['validate', 'worker', 'f', '--root', '/tmp'],
    ['profiles', 'other'],
    ['explain'],
    ['doctor', '--bad'],
    ['validate', 'checkpoint', 'file', '--root', 'relative', '--plan', 'p'],
  ]) {
    const r = spawnSync(process.execPath, ['bin/panda-suite.js', ...args, '--json'], {
      encoding: 'utf8',
    });
    assert.equal(r.status, 2);
    assert.equal(JSON.parse(r.stdout).diagnostics[0].code, 'USAGE');
    assert.equal(r.stderr, '');
  }
});
