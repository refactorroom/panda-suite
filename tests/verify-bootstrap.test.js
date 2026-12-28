'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const { once } = require('node:events');
const { setTimeout: delay } = require('node:timers/promises');
const { execFileSync, spawn, spawnSync } = require('node:child_process');
const fixture = require('./cli-fixture');
const sample = path.join(__dirname, 'fixtures/verify-app');
const skill = 'panda-verify-bootstrap';
const scripts = path.resolve(__dirname, '../skills', skill, 'scripts');
const folder = '.agents/skills';
const target = folder + '/verify-ledger';
const read = (file) => JSON.parse(fs.readFileSync(file, 'utf8'));

function project(t, packed = false) {
  const { cwd: temp } = fixture(t);
  const home = fs.realpathSync(temp);
  const cwd = path.join(home, 'app');
  fs.cpSync(sample, cwd, { recursive: true });
  const env = { ...process.env, HOME: home, TMPDIR: home, PANDA_SUITE_SKIP_UPDATE_CHECK: '1' };
  let helper = path.join(scripts, 'bootstrap.cjs');
  if (packed) {
    const [pack] = JSON.parse(
      execFileSync(
        'npm',
        ['pack', '--offline', '--ignore-scripts', '--json', '--pack-destination', home],
        { env },
      ),
    );
    execFileSync('tar', ['-xf', path.join(home, pack.filename), '-C', home]);
    const dest = path.join(home, 'installed');
    execFileSync(
      process.execPath,
      [
        path.join(home, 'package/bin/panda-suite.js'),
        'install',
        '--skill',
        skill,
        '--destination',
        dest,
      ],
      { cwd, env },
    );
    assert.deepEqual(
      fs.readdirSync(dest).filter((n) => n.startsWith('panda-')),
      [skill],
    );
    helper = path.join(dest, skill, 'scripts/bootstrap.cjs');
  }
  const config = read(path.join(cwd, 'features.json'));
  function generate(args, exit = 0, input = config) {
    const r = spawnSync(process.execPath, [helper, ...args], {
      cwd,
      env,
      input: Buffer.isBuffer(input) ? input : JSON.stringify(input),
      encoding: 'utf8',
    });
    assert.equal(r.status, exit, r.stderr);
    return exit ? r.stderr : JSON.parse(r.stdout);
  }
  function emit() {
    const plan = generate(['preview', 'ledger']);
    generate(['apply', 'ledger', folder, plan.digest]);
    for (const [name, value] of Object.entries(plan.files))
      assert.equal(fs.readFileSync(path.join(cwd, target, name), 'utf8'), value);
    const guide = fs.readFileSync(path.join(cwd, target, 'SKILL.md'), 'utf8');
    const command = guide.match(/^    node (.+)$/m)[1].split(' ');
    assert.equal(command[0], target + '/run.cjs');
    return command;
  }
  return { cwd, env, config, generate, emit };
}

async function rehearse(t, app, expected, cancel = false) {
  const child = spawn(process.execPath, app.emit(), {
    cwd: app.cwd,
    env: app.env,
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  const closed = once(child, 'close');
  let out = '',
    err = '';
  child.stdout.on('data', (data) => {
    out += data;
  });
  child.stderr.on('data', (data) => {
    err += data;
  });
  if (cancel) {
    const until = Date.now() + 4500;
    while (Date.now() < until && child.exitCode === null) {
      if (
        out.includes('\n') &&
        fs.existsSync(path.join(JSON.parse(out.split('\n')[0]).evidence, 'report.json.waiting'))
      ) {
        child.kill('SIGINT');
        break;
      }
      await delay(20);
    }
  }
  const [code] = await closed;
  t.diagnostic(out.trim() + ' ' + err.trim());
  assert.equal(code, expected ? 1 : 0, err);
  if (expected) assert.match(err, expected);
  const [meta, ...records] = out
    .trim()
    .split('\n')
    .map((line) => JSON.parse(line));
  assert.match(meta.revision, /^[a-f0-9]{64}$/);
  for (const item of records) {
    for (const p of item.processes) {
      assert.equal(p.exited, true);
      assert.throws(() => process.kill(p.pid, 0), { code: 'ESRCH' });
    }
    const file = path.join(meta.evidence, item.id + '.json');
    if (item.state) assert.deepEqual(read(file), item.state);
    if (fs.existsSync(file + '.worker')) {
      const pid = Number(fs.readFileSync(file + '.worker'));
      assert.deepEqual(read(file + '.exit'), { pid, code: 0 });
      assert.throws(() => process.kill(pid, 0), { code: 'ESRCH' });
      t.diagnostic('Owned worker exited ' + pid);
    }
  }
  return { meta, records };
}

test('static preview gates writes, preserves edits and rejects path escapes and stale inputs', (t) => {
  const { cwd, generate, config } = project(t);
  fs.writeFileSync(path.join(cwd, 'view.tsx'), '<Link href="/reports" />');
  const inventory = generate(['inspect']);
  const file = (name) => inventory.files.find((f) => f.path === name);
  assert.deepEqual(file('package.json').scripts, ['build']);
  assert.equal(file('cli.cjs').cli, true);
  assert.deepEqual(file('view.tsx').routes, ['/reports']);
  assert.ok(file('server.cjs').routes.includes('/ready'));
  assert.ok(file('Dockerfile') && file('schema.sql'));
  const p = generate(['preview', 'ledger']);
  assert.deepEqual(generate(['preview', 'ledger']), p);
  assert.equal(p.target, target);
  const map = JSON.parse(p.files['references/feature-map.json']);
  assert.equal(map.features[0].boot, 'none');
  assert.deepEqual(map.features[1].boot, ['node', 'server.cjs']);
  for (const slug of ['../outside', '-flag', 'dir/name', 'x;pwd', 'a'.repeat(49)])
    generate(['preview', slug], 1);
  for (const root of ['../skills', cwd, '/tmp']) generate(['preview', 'ledger', root], 1);
  generate(['preview', 'ledger'], 1, [{ ...config[0], readiness: [] }]);
  generate(['preview', 'ledger'], 1, [{ ...config[1], readiness: undefined }]);
  generate(['apply', 'ledger', folder], 1);
  generate(['apply', 'ledger', '.claude/skills', p.digest], 1);
  assert.deepEqual(fs.readdirSync(cwd).sort(), [...fs.readdirSync(sample), 'view.tsx'].sort());
  fs.appendFileSync(path.join(cwd, 'cli.cjs'), '\n');
  generate(['apply', 'ledger', folder, p.digest], 1);
  assert.ok(!fs.existsSync(path.join(cwd, folder)));
  fs.symlinkSync(cwd, path.join(cwd, '.claude'));
  generate(['preview', 'ledger', '.claude/skills'], 1);
  const next = generate(['preview', 'ledger']);
  generate(['apply', 'ledger', folder, next.digest]);
  const guide = path.join(cwd, target, 'SKILL.md');
  fs.writeFileSync(guide, 'human');
  generate(['apply', 'ledger', folder, next.digest], 1);
  assert.equal(fs.readFileSync(guide, 'utf8'), 'human');
});

test('packed standalone skill rehearses CLI and HTTP and leaves unrelated state and listener intact', async (t) => {
  const app = project(t, true);
  const data = path.join(app.cwd, 'ledger.db');
  fs.writeFileSync(data, 'existing');
  const prior = http.createServer((req, res) => res.end('existing'));
  prior.listen(0, '127.0.0.1');
  await once(prior, 'listening');
  t.after(() => prior.close());
  const port = prior.address().port;
  const {
    meta,
    records: [cli, api],
  } = await rehearse(t, app);
  assert.deepEqual([cli.probe, cli.output, cli.state], ['ledger 1', 'added 1', { entries: 1 }]);
  assert.deepEqual([api.probe, api.output, api.state], ['ready', 'report 1', { reads: 1 }]);
  assert.notEqual(api.port, port);
  assert.ok(fs.existsSync(path.join(meta.evidence, 'report.json.exit')));
  const other = project(t);
  other.config.shift();
  fs.writeFileSync(
    path.join(other.cwd, 'server.cjs'),
    'process.send({port:' + port + ',token:process.env.VERIFY_TOKEN});setInterval(()=>{},1000);',
  );
  await rehearse(t, other, /identity failed/);
  assert.equal(await (await fetch('http://127.0.0.1:' + port)).text(), 'existing');
  assert.equal(fs.readFileSync(data, 'utf8'), 'existing');
});

test('approval, project location and revision are checked before starting', (t) => {
  const { cwd, env, emit } = project(t);
  const [file, flag, digest] = emit();
  const run = (root, key) =>
    spawnSync(process.execPath, [path.join(cwd, file), flag, key], {
      cwd: root,
      env,
      encoding: 'utf8',
    });
  assert.match(run(cwd, 'stale').stderr, /approval/);
  assert.match(run(path.dirname(cwd), digest).stderr, /Wrong project/);
  fs.appendFileSync(path.join(cwd, 'cli.cjs'), '\n');
  assert.match(run(cwd, digest).stderr, /revision changed/);
});

test('a reused numeric PID cannot authorize cleanup', async () => {
  const { stop } = require(path.join(scripts, 'run.cjs'));
  let signalled = false;
  await assert.rejects(
    stop({
      pid: process.pid,
      kill() {
        signalled = true;
      },
    }),
    /Unknown child handle/,
  );
  assert.equal(signalled, false);
});

for (const [mode, expected] of [
  ['startup', /Entry failed/],
  ['readiness', /readiness/],
  ['timeout', /Timeout/],
  ['cancel', /Cancelled/],
])
  test('teardown after ' + mode, async (t) => {
    const app = project(t);
    app.config.shift();
    if (mode === 'startup') fs.writeFileSync(path.join(app.cwd, 'server.cjs'), 'process.exit(7);');
    else app.config[0].readiness = mode === 'readiness' ? '/absent' : '/wait';
    const { meta } = await rehearse(t, app, expected, mode === 'cancel');
    if (mode !== 'startup') assert.ok(fs.existsSync(path.join(meta.evidence, 'report.json.exit')));
    assert.ok(!fs.existsSync(path.join(meta.evidence, 'report.json')));
  });

test('a passing readiness probe cannot supply the action evidence', async (t) => {
  const app = project(t);
  app.config.pop();
  app.config[0].readiness = ['add'];
  app.config[0].probe = 'added 1';
  const { records } = await rehearse(t, app, /before action/);
  assert.equal(records[0].processes.length, 1);
});

test('reject duplicate, null or malformed data and revalidate approved maps before dispatch', (t) => {
  const { cwd, env, emit, generate, config } = project(t);
  const args = ['preview', 'ledger'];
  const raw = JSON.stringify(config);
  assert.match(
    generate(args, 1, Buffer.from(raw.replace('"entry":', '"en\\u0074ry":"other.cjs","entry":'))),
    /Duplicate/,
  );
  assert.match(generate(args, 1, [{ ...config[0], state: null }]), /Invalid JSON in verifier data/);
  const bad = Buffer.from(raw);
  bad[bad.indexOf(config[0].expectation)] = 255;
  assert.match(generate(args, 1, bad), /utf-8/i);
  const command = emit();
  const file = path.join(cwd, target, 'references/feature-map.json');
  const map = read(file);
  for (const modified of [
    { ...map, extra: true },
    { ...map, features: [{ ...map.features[0], boot: 'server' }, map.features[1]] },
    { ...map, sources: {} },
  ]) {
    const bytes = JSON.stringify(modified);
    fs.writeFileSync(file, bytes);
    command[2] = require('node:crypto').createHash('sha256').update(bytes).digest('hex');
    const result = spawnSync(process.execPath, command, { cwd, env, encoding: 'utf8' });
    assert.equal(result.status, 1);
    assert.match(result.stderr, /invalid map/);
    assert.equal(result.stdout, '');
  }
});

test('failed runner creation reports effects, hides guide and resumes only matching files', (t) => {
  const { generate, cwd, env } = project(t);
  const proposal = generate(['preview', 'ledger']);
  const hook = path.join(env.HOME, 'interrupt.cjs');
  fs.writeFileSync(
    hook,
    `
 const fs=require('node:fs');
 const open=fs.openSync;
 fs.openSync=function(file,...args){
   if(file==='${target}/run.cjs') throw Error('simulated failure');
   return open.call(fs,file,...args);
 };
 `,
  );
  const args = ['ledger', folder, proposal.digest];
  env.NODE_OPTIONS = '--require=' + JSON.stringify(hook);
  const failure = generate(['apply', ...args], 1);
  delete env.NODE_OPTIONS;
  const report = JSON.parse(failure.split('\n')[0]);
  const map = target + '/references/feature-map.json';
  assert.deepEqual(
    report.effects.map((e) => e.path),
    ['.agents', folder, target, target + '/references', map],
  );
  assert.ok(!fs.existsSync(path.join(cwd, target, 'SKILL.md')));
  const file = path.join(cwd, map);
  const original = fs.readFileSync(file);
  fs.writeFileSync(file, 'human edit');
  assert.match(generate(['resume', ...args], 1), /Preserve changed/);
  assert.equal(fs.readFileSync(file, 'utf8'), 'human edit');
  assert.ok(!fs.existsSync(path.join(cwd, target, 'run.cjs')));
  fs.writeFileSync(file, original);
  generate(['resume', 'ledger', folder, 'stale'], 1);
  const result = generate(['resume', ...args]);
  assert.equal(result.effects.find((e) => e.path === map).status, 'matched');
  for (const [name, bytes] of Object.entries(proposal.files))
    assert.equal(fs.readFileSync(path.join(cwd, target, name), 'utf8'), bytes);
  generate(['resume', ...args], 1);
});

function editEntry(app, entry, before, after) {
  const file = path.join(app.cwd, entry);
  const source = fs.readFileSync(file, 'utf8');
  assert.ok(source.includes(before));
  fs.writeFileSync(file, source.replace(before, after));
}

test('CLI readiness cannot change an approved source before the second launch', async (t) => {
  for (const change of [
    "fs.appendFileSync(__filename, ' ')",
    'fs.unlinkSync(__filename)',
    "fs.renameSync(__filename, 'copy.cjs'); fs.symlinkSync('copy.cjs', __filename)",
    "fs.appendFileSync('package.json', ' ')",
    "fs.appendFileSync('server.cjs', ' ')",
  ]) {
    const app = project(t);
    editEntry(app, 'cli.cjs', "console.log('ledger 1');", `{ ${change}; console.log('ledger 1'); }`);
    const { meta, records } = await rehearse(t, app, /revision changed/);
    assert.equal(records.length, 1);
    assert.equal(records[0].processes.length, 1);
    assert.equal(records[0].probe, 'ledger 1');
    assert.ok(!records[0].observed && !fs.existsSync(path.join(meta.evidence, 'add.json')));
  }
});

test('HTTP readiness and the end of an action require the reviewed revision', async (t) => {
  const http = project(t);
  http.config.shift();
  editEntry(
    http,
    'server.cjs',
    "return res.end('ready');",
    "{ fs.appendFileSync(__filename, ' '); return res.end('ready'); }",
  );
  const { meta, records } = await rehearse(t, http, /revision changed/);
  assert.equal(records[0].probe, 'ready');
  assert.ok(!records[0].httpStatus && !fs.existsSync(path.join(meta.evidence, 'report.json')));

  const cli = project(t);
  cli.config.pop();
  editEntry(
    cli,
    'cli.cjs',
    "console.log('added 1');",
    "fs.unlinkSync(__filename); console.log('added 1');",
  );
  const changed = await rehearse(t, cli, /revision changed/);
  assert.equal(changed.records[0].processes.length, 2);
  assert.equal(changed.records[0].output, 'added 1');
});

test('clean shutdown cannot replace or remove the state proved by the action', async (t) => {
  for (const effect of [
    "fs.writeFileSync(file, JSON.stringify({ reads: 2 }))",
    'fs.unlinkSync(file)',
    "fs.renameSync(file, file + '.copy'); fs.symlinkSync(file + '.copy', file)",
  ]) {
    const app = project(t, true);
    app.config.shift();
    editEntry(app, 'server.cjs', 'server.close();', `${effect}; server.close();`);
    const { records } = await rehearse(t, app, /persisted state/);
    assert.deepEqual(records[0].actionState, { reads: 1 });
    assert.equal(records[0].output, 'report 1');
    assert.equal(records[0].processes[0].code, 0);
  }
});

test('state comparisons reject unsafe integers and duplicate keys in both directions', async (t) => {
  const app = project(t, true);
  app.config.pop();
  const input = JSON.stringify(app.config);
  for (const raw of [
    '{"v":[9007199254740992]}',
    '{"v":[9007199254740993]}',
    '{"v":[-9007199254740992]}',
    '{"v":[-9007199254740993]}',
    '{"v":0,"v":1}',
  ]) {
    const data = Buffer.from(input.replace('{"entries":1}', raw));
    assert.match(app.generate(['preview', 'ledger'], 1, data), /Invalid JSON|Duplicate/);
    const observed = project(t);
    observed.config.pop();
    editEntry(observed, 'cli.cjs', 'JSON.stringify({ entries: 1 })', `'${raw}'`);
    await rehearse(t, observed, /Invalid JSON|Duplicate/);
  }
  assert.ok(!fs.existsSync(path.join(app.cwd, folder)));
  const state = { v: [Number.MIN_SAFE_INTEGER, Number.MAX_SAFE_INTEGER, 1.25, '9007199254740993'] };
  app.config[0].state = state;
  editEntry(app, 'cli.cjs', 'JSON.stringify({ entries: 1 })', `'${JSON.stringify(state)}'`);
  const { records } = await rehearse(t, app);
  assert.deepEqual(records[0].state, state);
});
