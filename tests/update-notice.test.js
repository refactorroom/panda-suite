'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { checkForUpdate } = require('../bin/update-notice');

test('offers the latest release and forwards the original CLI arguments on acceptance', async () => {
  const calls = [];
  const handled = await checkForUpdate({ interactive: true, current: '1.8.0', args: ['install', '--all'], latest: async () => '1.9.0', ask: async version => { calls.push(version); return true; }, launch: (version, args) => { calls.push([version, args]); return 7; } });
  assert.deepEqual(calls, ['1.9.0', ['1.9.0', ['install', '--all']]]);
  assert.equal(handled, 7);
});

test('continues locally when declined, current, offline, or noninteractive', async () => {
  let asked = 0;
  const base = { interactive: true, current: '1.8.0', args: ['update'], latest: async () => '1.9.0', ask: async () => { asked++; return false; }, launch: () => { throw Error('must not launch'); } };
  assert.equal(await checkForUpdate(base), null);
  assert.equal(await checkForUpdate({ ...base, latest: async () => '1.8.0' }), null);
  assert.equal(await checkForUpdate({ ...base, latest: async () => { throw Error('offline'); } }), null);
  assert.equal(await checkForUpdate({ ...base, interactive: false, latest: async () => { throw Error('must not check'); } }), null);
  assert.equal(asked, 1);
});

test('CLI accepts an update and runs the newer package with the same arguments', () => {
  const fs = require('node:fs');
  const os = require('node:os');
  const path = require('node:path');
  const { spawnSync } = require('node:child_process');
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'panda-update-test-'));
  try {
    const preload = path.join(tmp, 'preload.js');
    const calls = path.join(tmp, 'calls.json');
    fs.writeFileSync(preload, `
      const { EventEmitter } = require('node:events');
      Object.defineProperty(process.stdin, 'isTTY', { value: true });
      Object.defineProperty(process.stderr, 'isTTY', { value: true });
      require('node:https').get = (url, options, callback) => {
        const req = new EventEmitter(); req.setTimeout = () => {}; req.destroy = error => req.emit('error', error);
        process.nextTick(() => { const res = new EventEmitter(); res.statusCode = 200; res.setEncoding = () => {}; callback(res); res.emit('data', '{"version":"99.0.0"}'); res.emit('end'); });
        return req;
      };
      require('node:child_process').spawnSync = (command, args, options) => {
        require('node:fs').writeFileSync(${JSON.stringify(calls)}, JSON.stringify({command, args, skip: options.env.PANDA_SUITE_SKIP_UPDATE_CHECK}));
        return { status: 0 };
      };
    `);
    const cli = path.join(__dirname, '../bin/panda-suite.js');
    const result = spawnSync(process.execPath, ['--require', preload, cli, 'update', '--destination', path.join(tmp, 'dest')], { input: 'y\n', encoding: 'utf8', env: { ...process.env, CI: '', PANDA_SUITE_SKIP_UPDATE_CHECK: '' } });
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.stderr, /99\.0\.0/);
    const invoked = JSON.parse(fs.readFileSync(calls, 'utf8'));
    assert.deepEqual(invoked.args, ['--yes', 'panda-suite@99.0.0', 'update', '--destination', path.join(tmp, 'dest')]);
    assert.equal(invoked.skip, '1');
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
});

test('CLI continues with the current version when the newer one cannot start', () => {
  const fs = require('node:fs');
  const os = require('node:os');
  const path = require('node:path');
  const { spawnSync } = require('node:child_process');
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'panda-update-test-'));
  try {
    const preload = path.join(tmp, 'preload.js');
    fs.writeFileSync(preload, `
      const { EventEmitter } = require('node:events');
      Object.defineProperty(process.stdin, 'isTTY', { value: true });
      Object.defineProperty(process.stderr, 'isTTY', { value: true });
      require('node:https').get = (url, options, callback) => {
        const req = new EventEmitter(); req.setTimeout = () => {}; req.destroy = error => req.emit('error', error);
        process.nextTick(() => { const res = new EventEmitter(); res.statusCode = 200; res.setEncoding = () => {}; callback(res); res.emit('data', '{"version":"99.0.0"}'); res.emit('end'); });
        return req;
      };
      // Mimic Node on Windows refusing to spawn npx.cmd without a shell.
      require('node:child_process').spawnSync = () => ({ status: null, error: Object.assign(Error('spawnSync npx.cmd EINVAL'), { code: 'EINVAL' }) });
    `);
    const cli = path.join(__dirname, '../bin/panda-suite.js');
    const dest = path.join(tmp, 'dest');
    const result = spawnSync(process.execPath, ['--require', preload, cli, 'install', '--skill', 'panda-lead', '--destination', dest], { input: 'y\n', encoding: 'utf8', env: { ...process.env, CI: '', PANDA_SUITE_SKIP_UPDATE_CHECK: '' } });
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.stderr, /continuing with the current version/);
    assert.ok(fs.existsSync(path.join(dest, 'panda-lead', 'SKILL.md')), 'the requested install ran locally');
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
});

test('build metadata containing a hyphen is not a prerelease, but a real prerelease still gets the release', async () => {
  const offered = async current => {
    let asked = false;
    await checkForUpdate({ interactive: true, current, args: [], latest: async () => '1.9.2', ask: async () => { asked = true; return false; }, launch() {} });
    return asked;
  };
  const expected = { '1.9.2': false, '1.9.2-rc.1': true, '1.9.2+build-5': false, '1.9.2+build.5': false, '1.9.2-rc.1+build-5': true, '1.9.1': true, '1.9.3': false };
  for (const [current, offer] of Object.entries(expected)) assert.equal(await offered(current), offer, current);
});

test('launch exits nonzero when the newer run is killed by a signal or fails, and passes success through', { skip: process.platform === 'win32' }, () => {
  const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
  const { launch } = require('../bin/update-notice');
  const bin = fs.mkdtempSync(path.join(os.tmpdir(), 'panda-npx-'));
  const savedPath = process.env.PATH;
  try {
    const cases = { 'kill -9 $$': r => assert.notEqual(r, 0, 'signal-killed child must not report success'), 'exit 3': r => assert.equal(r, 3), 'exit 0': r => assert.equal(r, 0) };
    for (const [body, check] of Object.entries(cases)) {
      fs.writeFileSync(path.join(bin, 'npx'), `#!/bin/sh\n${body}\n`, { mode: 0o755 });
      process.env.PATH = `${bin}${path.delimiter}${savedPath}`;
      check(launch('9.9.9', ['install', '--all']));
    }
  } finally { process.env.PATH = savedPath; fs.rmSync(bin, { recursive: true, force: true }); }
});


test('project locks bypass an interactive registry check and leave global installs independent', (t) => {
  const fs = require('node:fs');
  const path = require('node:path');
  const { spawnSync } = require('node:child_process');
  const fixture = require('./cli-fixture');
  const { cwd, run } = fixture(t, fixture.pinned(t));
  const hook = path.join(cwd, 'notice.cjs');
  fs.writeFileSync(hook, [
    "Object.defineProperty(process.stdin, 'isTTY', {value:true});",
    "Object.defineProperty(process.stderr, 'isTTY', {value:true});",
    "require('node:https').get=()=>process.exit(88);",
    "require('node:child_process').spawnSync=()=>process.exit(89);",
  ].join('\n'));
  const env = { HOME: path.join(cwd,'home'), CI:'', PANDA_SUITE_SKIP_UPDATE_CHECK:'',
    NODE_OPTIONS:'--require='+hook };
  const install = ['install','--profile','core'];
  run([...install,'--write-lock'],0,env);
  run(install,0,env);
  run(['update'],0,env);
  run(['update','--repin'],0,env);
  fs.writeFileSync(path.join(cwd,'.panda/skills-lock.json'),'{}');
  run(['update'],1,env);
  const global = args => spawnSync(process.execPath,[require.resolve('../bin/panda-suite.js'),...args],
    {cwd,env:{...process.env,...env}});
  assert.equal(global(install).status,88);
  assert.equal(global([...install,'--write-lock']).status,1);
  assert.ok(!fs.existsSync(env.HOME));
});
