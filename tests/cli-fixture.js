const fs = require('node:fs'),
  path = require('node:path'),
  os = require('node:os');
const { spawnSync } = require('node:child_process');
const assert = require('node:assert/strict');
module.exports = function fixture(t) {
  const cwd = fs.mkdtempSync(path.join(os.tmpdir(), 'suite-'));
  t.after(() => fs.rmSync(cwd, { recursive: true, force: true }));
  const dest = path.join(cwd, 'dest'),
    state = path.join(dest, '.panda-suite-state.json');
  function run(args, exit = 0, extra = {}) {
    const result = spawnSync(
      process.execPath,
      [path.join(__dirname, '../bin/panda-suite.js'), ...args, '--destination', dest],
      {
        cwd,
        encoding: 'utf8',
        env: { ...process.env, HOME: cwd, PANDA_SUITE_SKIP_UPDATE_CHECK: '1', ...extra },
      },
    );
    assert.equal(result.status, exit, result.stderr);
    return result.stdout + result.stderr;
  }
  return { cwd, dest, state, run, read: () => JSON.parse(fs.readFileSync(state)) };
};
