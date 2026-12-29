const { spawnSync } = require('node:child_process');
const fs = require('node:fs'),
  path = require('node:path');
const root = path.resolve('skills/panda-design');
function fixture(t) {
  const dir = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'design-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  fs.cpSync(root + '/assets/contracts/example', dir, { recursive: true });
  const file = (name) => path.join(dir, name);
  const read = (name) => JSON.parse(fs.readFileSync(file(name)));
  const write = (name, data) =>
    fs.writeFileSync(file(name), JSON.stringify(data));
  function run(mode = 'check', expected = 0) {
    const result = spawnSync(
      process.execPath,
      [
        root + '/scripts/harness.mjs',
        mode,
        '--contract',
        'contract.json',
        ...(mode === 'evaluate' ? ['--evidence', 'evidence.json'] : []),
      ],
      { cwd: dir, encoding: 'utf8' },
    );
    require('node:assert/strict').equal(
      result.status,
      expected,
      result.stderr + result.stdout.slice(0, 400),
    );
    return JSON.parse(result.stdout);
  }
  return { file, read, write, run, dir };
}
module.exports = { fixture, root };
