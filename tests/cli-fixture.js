const fs = require('node:fs'),
  path = require('node:path'),
  os = require('node:os');
const { spawnSync } = require('node:child_process');
const assert = require('node:assert/strict');
module.exports = function fixture(t, cli = require.resolve('../bin/panda-suite.js')) {
  const cwd = fs.mkdtempSync(path.join(os.tmpdir(), 'suite-'));
  t.after(() => fs.rmSync(cwd, { recursive: true, force: true }));
  const dest = path.join(cwd, 'dest'),
    state = path.join(dest, '.panda-suite-state.json');
  function run(args, exit = 0, extra = {}) {
    const result = spawnSync(
      process.execPath,
      [cli, ...args, '--destination', dest],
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

// Before a release is tagged the source package cannot issue pins. Give only
// lock tests an isolated, committed copy. No bypass or Git access in the CLI.
module.exports.pinned = function pinned(t, cli = require.resolve('../bin/panda-suite.js')) {
  const root = path.dirname(path.dirname(cli));
  const { current } = require(path.join(root, 'bin/release.js')).identity();
  if (current.commit) return cli;
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'pin-source-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const index = JSON.parse(fs.readFileSync(path.join(root, 'bin/release-index.json')));
  for (const name of ['bin', 'skills', ...Object.keys(index.files)]) {
    fs.cpSync(path.join(root, name), path.join(dir, name), { recursive: true });
  }
  const git = (...args) => require('node:child_process').execFileSync(
    'git', ['-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
      '-c', 'commit.gpgSign=false', '-c', 'core.hooksPath=/dev/null', ...args],
    {
      cwd: dir,
      encoding: 'utf8',
      env: {
        PATH: process.env.PATH,
        GIT_CONFIG_GLOBAL: os.devNull,
        GIT_CONFIG_NOSYSTEM: '1',
        GIT_ALLOW_PROTOCOL: 'file',
      },
    },
  ).trim();
  git('init', '-q');
  git('add', '-f', '.');
  git('commit', '-qm', 'Unreleased pin fixture');
  index.commit = git('rev-parse', 'HEAD');
  const raw = JSON.stringify(index, null, 2) + '\n';
  fs.writeFileSync(path.join(dir, 'bin/release-index.json'), raw);
  const file = path.join(dir, 'bin/release.js');
  const sha = require('../bin/state').hash(raw);
  fs.writeFileSync(file, fs.readFileSync(file, 'utf8').replace(
    /^const releaseDigest = '[a-f0-9]{64}';$/m, "const releaseDigest = '" + sha + "';",
  ));
  assert.equal(require(file).identity().current.commit, index.commit);
  return path.join(dir, 'bin/panda-suite.js');
};
