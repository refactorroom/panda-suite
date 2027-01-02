'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { hash, stateName } = require('../bin/state');
const { tree } = require('../bin/inventory');
const inventory = require('../bin/skill-inventory.json');

const cli = require('./cli-fixture').pinned(require('node:test'));

function project(t, name = 'dest') {
  const { cwd } = require('./cli-fixture')(t);
  const dest = path.join(cwd, name);
  const file = path.join(cwd, '.panda/skills-lock.json');
  const state = path.join(dest, stateName);
  const run = (args, code = 0, extra = {}) => {
    const r = spawnSync(
      process.execPath,
      [cli, ...args, '--destination', dest],
      {
        cwd,
        encoding: 'utf8',
        env: { ...process.env, HOME: path.join(cwd, 'home'), ...extra },
      },
    );
    assert.equal(r.status, code, args.join(' ') + '\n' + r.stderr);
    return r.stdout + r.stderr;
  };
  function write(data) {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, typeof data === 'string' ? data : JSON.stringify(data));
  }
  return { cwd, file, state, dest, run, write, read: () => JSON.parse(fs.readFileSync(file)) };
}

const create = ['install', '--skill', 'panda-plan', '--write-lock'];

test('canonical project lock previews a complete selection, including retained members', (t) => {
  pinnedGuidance(t);
  const a = project(t, '.agents/skills'),
    b = project(t, '.claude/skills');
  a.run(['install', '--skill', 'panda-logo']);
  const before = tree(a.cwd);
  const args = ['install', '--profile', 'core', '--write-lock'];
  const plan = JSON.parse(a.run([...args, '--dry-run']));
  assert.deepEqual(tree(a.cwd), before);
  assert.deepEqual(plan.retain, ['panda-logo']);
  assert.equal(plan.lock.action, 'create');
  a.run(args);
  const lock = a.read();
  assert.deepEqual(plan.lock.after, lock);
  assert.equal(
    lock.inventory_sha256,
    hash(fs.readFileSync(require.resolve('../bin/skill-inventory.json'))),
  );
  assert.equal(lock.version, require('../package.json').version);
  assert.match(lock.commit, /^[a-f0-9]{40}$/);
  const names = [...plan.add, ...plan.retain].sort();
  assert.deepEqual(lock.selector, { names });
  assert.deepEqual(Object.keys(lock.skills), names);
  assert.equal(names.length, 9);
  b.write(lock);
  b.run(['install']);
  for (const name of names) {
    assert.deepEqual(lock.skills[name], inventory[name]);
    assert.deepEqual(tree(path.join(a.dest, name)), tree(path.join(b.dest, name)));
  }
  assert.equal(JSON.parse(b.run(['doctor', '--json'])).data.checks.lock.status, 'ok');
  const saved = tree(b.cwd);
  b.run(['install']);
  b.run(['update']);
  b.run(['update', '--repin']);
  assert.deepEqual(tree(b.cwd), saved);
});

test('reject invalid, unavailable and swapped selections before making even the destination', (t) => {
  const a = project(t),
    b = project(t);
  a.run(create);
  const lock = a.read();
  for (const fields of [
    { version: 'latest' },
    { version: '9.8.7' },
    { package: 'other' },
    { commit: 'main' },
    { commit: 'a'.repeat(40) },
    { inventory_sha256: 'a'.repeat(64) },
    { selector: { names: [] } },
    { selector: { all: true } },
    { selector: { names: ['panda-plan', 'panda-plan'] } },
    { selector: { profile: 'core', names: ['panda-plan'] } },
    { skills: {} },
    { skills: { 'panda-plan': { 'SKILL.md': 'a'.repeat(64) } } },
    { extra: true },
  ]) {
    b.write({ ...lock, ...fields });
    const saved = tree(b.cwd);
    b.run(['install'], 1);
    assert.deepEqual(tree(b.cwd), saved);
  }
  b.write(JSON.stringify(lock).replace('"skills":{', '"skills":{"panda-\\u0070lan":{},'));
  b.run(['install'], 1);
  b.write(lock);
  for (const command of [
    ['install', '--all'],
    ['install', '--profile', 'core'],
    ['install', '--skill', 'panda-plan', '--skill', 'panda-plan'],
    ['init', '--yes', '--stub', 'AGENTS.md'],
    ['install', '--skill', 'panda-test', '--write-lock'],
  ])
    b.run(command, 1);
  assert.deepEqual(fs.readdirSync(b.cwd), ['.panda']);
  fs.unlinkSync(b.file);
  fs.symlinkSync(a.file, b.file);
  b.run(create, 1);
  assert.ok(!fs.existsSync(b.dest));
  assert.deepEqual(a.read(), lock);
});

test('repin is explicit and rollback preserves project bytes and reports disagreement', (t) => {
  const { run, file, read, cwd, state } = project(t);
  run(create);
  const config = path.join(cwd, '.panda/config.json');
  fs.writeFileSync(config, '{"schema_version":1, "profile":"core"}\n');
  const before = tree(cwd);
  const args = ['update', '--profile', 'core'];
  run(args, 1);
  const preview = JSON.parse(run([...args, '--repin', '--dry-run']));
  assert.deepEqual(preview.lock.before, read());
  assert.deepEqual(preview.lock.after.selector, { profile: 'core' });
  assert.equal(Object.keys(preview.lock.after.skills).length, 8);
  assert.deepEqual(tree(cwd), before);
  run([...args, '--repin']);
  assert.deepEqual(read(), preview.lock.after);
  const saved = tree(path.dirname(file));
  const updated = tree(cwd);
  run(['update']);
  run(['rollback', '--dry-run']);
  assert.deepEqual(tree(cwd), updated);
  assert.match(run(['rollback']), /lock.*mismatch/i);
  assert.deepEqual(tree(path.dirname(file)), saved);
  assert.deepEqual(Object.keys(JSON.parse(fs.readFileSync(state)).skills), ['panda-plan']);
  assert.match(run(['doctor'], 1), /lock.*mismatch/i);
  const doctor = JSON.parse(run(['doctor', '--json'], 1));
  assert.equal(doctor.data.checks.lock.status, 'mismatch');
  assert.equal(doctor.data.checks.config.status, 'mismatch');
  assert.deepEqual(
    doctor.diagnostics.map((d) => d.code),
    ['PROJECT_CONFIG', 'PROJECT_LOCK'],
  );
  run(['rollback'], 1);
  run(['update']);
  assert.equal(JSON.parse(run(['doctor', '--json'])).data.checks.lock.status, 'ok');
  assert.deepEqual(tree(path.dirname(file)), saved);
});

function inject(cwd, source) {
  const file = path.join(cwd, 'fault.cjs');
  fs.writeFileSync(file, "const fs=require('fs');\n" + source);
  return { NODE_OPTIONS: '--require=' + file };
}

test('a failed lock create retries only publication and never consumes a recovery point', (t) => {
  const { run, file, read, state, cwd, dest } = project(t);
  const fault = inject(cwd, "fs.linkSync=()=>{throw Error('disk full')}");
  assert.match(run(create, 1, fault), /Managed installation complete.*lock incomplete.*disk full/);
  assert.ok(!fs.existsSync(file));
  assert.ok(!fs.existsSync(file + '.lock'));
  const managed = tree(dest);
  const backup = path.join(cwd, JSON.parse(fs.readFileSync(state)).previous.path);
  const original = fs.readFileSync(backup);
  assert.deepEqual(JSON.parse(run([...create, '--dry-run'])).retain, ['panda-plan']);
  run(create);
  assert.deepEqual(read().skills['panda-plan'], inventory['panda-plan']);
  assert.deepEqual(tree(dest), managed);
  assert.deepEqual(fs.readFileSync(backup), original);
});

test('changes before managed writes or during staging invalidate the selection', (t) => {
  const { run, file, cwd } = project(t);
  run(create);
  const args = ['update', '--profile', 'core', '--repin'];
  for (const phase of ['preview', 'intent.json', 'done-panda-debugger']) {
    const swap = inject(
      cwd,
      'let done=false; const log=console.log,write=fs.writeFileSync;' +
        "function swap(){if(!done){done=true;fs.appendFileSync('.panda/skills-lock.json',' ');}}" +
        (phase === 'preview'
          ? 'console.log=(...args)=>{log(...args);swap()};fs.mkdirSync=()=>process.exit(93);'
          : "fs.writeFileSync=(fd,...args)=>{write(fd,...args);if(fs.existsSync('dest/.panda-suite-transaction/" +
            phase +
            "'))swap()};"),
    );
    const old = fs.readFileSync(file, 'utf8');
    const before = tree(cwd);
    assert.match(run(args, 1, swap), /lock changed/);
    assert.equal(fs.readFileSync(file, 'utf8'), old + ' ');
    fs.writeFileSync(file, old);
    assert.deepEqual(tree(cwd), before);
  }
});

test('concurrent project edit survives a managed commit, repin resumes without another update', (t) => {
  const { run, file, state, cwd } = project(t);
  run(create);
  const old = fs.readFileSync(file, 'utf8');
  const race = inject(
    cwd,
    "const sync=fs.fsyncSync;fs.fsyncSync=fd=>{sync(fd);if(fs.existsSync('.panda/skills-lock.json.lock'))fs.appendFileSync('.panda/skills-lock.json','  ')}",
  );
  const args = ['update', '--profile', 'core', '--repin'];
  assert.match(run(args, 1, race), /Managed installation complete.*lock incomplete.*changed/);
  assert.equal(fs.readFileSync(file, 'utf8'), old + '  ');
  assert.ok(!fs.existsSync(file + '.lock'));
  assert.equal(JSON.parse(run(['doctor', '--json'], 1)).data.checks.lock.status, 'mismatch');
  const prior = fs.readFileSync(state);
  const backup = path.join(cwd, JSON.parse(prior).previous.path);
  const bytes = fs.readFileSync(backup);
  run(['update'], 1);
  run(args);
  assert.deepEqual(prior, fs.readFileSync(state));
  assert.deepEqual(bytes, fs.readFileSync(backup));
  run(['doctor']);
});

test('an exclusive lock create never replaces a late arrival or removes foreign staging', (t) => {
  const { run, cwd, file } = project(t);
  const fault = inject(
    cwd,
    "const link=fs.linkSync;fs.linkSync=(src,dest)=>{fs.writeFileSync(dest,'human');link(src,dest)}",
  );
  assert.match(run(create, 1, fault), /lock incomplete/);
  assert.equal(fs.readFileSync(file, 'utf8'), 'human');
  assert.ok(!fs.existsSync(file + '.lock'));
  fs.unlinkSync(file);
  fs.writeFileSync(file + '.lock', 'another writer');
  const before = tree(cwd);
  assert.match(run(create, 1), /pending/);
  assert.equal(JSON.parse(run(['doctor', '--json'], 1)).data.checks.lock.status, 'interrupted');
  assert.deepEqual(tree(cwd), before);
});

test('backup corruption and late skill collisions never publish the proposed pin', (t) => {
  const { run, cwd, dest, state, file } = project(t);
  run(create);
  const initial = fs.readFileSync(file);
  const before = fs.readFileSync(state);
  const fault = inject(
    cwd,
    "const mkdir=fs.mkdirSync;fs.mkdirSync=(dir,...args)=>{if(dir.endsWith('/dest/panda-git')){mkdir(dir);fs.writeFileSync(dir+'/user','keep')}return mkdir(dir,...args)}",
  );
  run(['update', '--repin', '--profile', 'core'], 1, fault);
  assert.equal(fs.readFileSync(path.join(dest, 'panda-git/user'), 'utf8'), 'keep');
  assert.deepEqual(fs.readFileSync(file), initial);
  assert.deepEqual(fs.readFileSync(state), before);
  assert.ok(!fs.existsSync(path.join(dest, 'panda-debugger')));
  const backup = path.join(cwd, JSON.parse(before).previous.path);
  fs.appendFileSync(backup, ' ');
  const saved = tree(cwd);
  for (const args of [['rollback'], ['update', '--repin']])
    assert.match(run(args, 1), /corrupt snapshot/);
  assert.deepEqual(tree(cwd), saved);
});

test('rollback still works with an invalid lock and never echoes its contents', (t) => {
  const { run, file, write } = project(t);
  run(create);
  write('{"secret":"not-for-output"}');
  const json = run(['doctor', '--json'], 1);
  assert.equal(JSON.parse(json).data.checks.lock.status, 'invalid');
  assert.doesNotMatch(json, /not-for-output/);
  assert.match(run(['rollback']), /lock.*invalid/i);
  assert.equal(fs.readFileSync(file, 'utf8'), '{"secret":"not-for-output"}');
  assert.ok(
    JSON.parse(run(['doctor', '--json'], 1)).diagnostics.some((d) => d.code === 'NO_STATE'),
  );
});

test('a local edit during project staging prevents publication', (t) => {
  const { run, file, cwd, dest } = project(t);
  const fault = inject(
    cwd,
    "const sync=fs.fsyncSync;fs.fsyncSync=fd=>{sync(fd);if(fs.existsSync('.panda/skills-lock.json.lock'))fs.appendFileSync('dest/panda-plan/SKILL.md','local edit')}",
  );
  assert.match(run(create, 1, fault), /Managed installation complete.*lock incomplete/);
  assert.ok(!fs.existsSync(file));
  assert.match(fs.readFileSync(path.join(dest, 'panda-plan/SKILL.md'), 'utf8'), /local edit$/);
  run(create, 1);
});

test('an absent destination with a valid pin reports a mismatch and NO_STATE', (t) => {
  const { run } = project(t);
  run(create);
  run(['rollback']);
  const report = JSON.parse(run(['doctor', '--json'], 1));
  assert.deepEqual(
    report.diagnostics.map((d) => d.code),
    ['NO_STATE', 'PROJECT_LOCK'],
  );
  assert.equal(report.data.checks.lock.status, 'mismatch');
});

test('a lock appearing during the update prompt stops a floating relaunch', (t) => {
  const { cwd, run, dest } = project(t);
  const fault = inject(
    cwd,
    [
      "Object.defineProperty(process.stdin,'isTTY',{value:true});",
      "Object.defineProperty(process.stderr,'isTTY',{value:true});",
      'const notice=require(' + JSON.stringify(path.join(path.dirname(cli), 'update-notice.js')) + ');',
      "notice.latestVersion=async()=> '99.0.0';",
      "notice.ask=async()=>{fs.mkdirSync('.panda');fs.writeFileSync('.panda/skills-lock.json','{}');return true;};",
      'notice.launch=()=>process.exit(87);',
    ].join('\n'),
  );
  assert.match(
    run(['install', '--profile', 'core'], 1, {
      ...fault,
      CI: '',
      PANDA_SUITE_SKIP_UPDATE_CHECK: '',
    }),
    /lock changed/,
  );
  assert.ok(!fs.existsSync(dest));
});

test('a stopped project write leaves ownership evidence for doctor', (t) => {
  const { run, cwd, file } = project(t);
  const fault = inject(
    cwd,
    "const sync=fs.fsyncSync;fs.fsyncSync=fd=>{sync(fd);if(fs.existsSync('.panda/skills-lock.json.lock'))process.exit(88)}",
  );
  run(create, 88, fault);
  const before = tree(cwd);
  const report = JSON.parse(run(['doctor', '--json'], 1));
  assert.equal(report.data.checks.lock.status, 'interrupted');
  assert.ok(report.diagnostics.some((d) => d.code === 'LOCKED'));
  assert.equal(report.data.archive, 'verified');
  assert.ok(fs.existsSync(file + '.lock'));
  run(create, 1);
  assert.deepEqual(tree(cwd), before);
});

test('host folder aliases cannot bypass pin checks or turn a global install into a project', (t) => {
  for (const dir of ['.Agents/Skills', '.Claude/skills']) {
    const { cwd, run, dest, write } = project(t, dir);
    const seed = project(t);
    seed.run(create);
    write(seed.read());
    const before = tree(cwd);
    assert.match(run(['install', '--profile', 'full'], 1), /conflicts with project lock/);
    assert.deepEqual(tree(cwd), before);
    run(['install']);
    assert.deepEqual(
      Object.keys(tree(dest)).filter((n) => n.endsWith('SKILL.md')),
      ['panda-plan/SKILL.md'],
    );
    const global = { HOME: cwd };
    run(create, 1, global);
    const status = (env) => JSON.parse(run(['doctor', '--json'], 0, env)).data.checks.lock.status;
    assert.equal(status(global), 'not-applicable');
    const alias = path.join(path.dirname(cwd), path.basename(cwd).toUpperCase());
    if (fs.existsSync(alias) && fs.statSync(alias).ino === fs.statSync(cwd).ino)
      assert.equal(status({ HOME: alias }), 'not-applicable');
  }
});

test('text and JSON doctor agree on unavailable release with no installed state', (t) => {
  const a = project(t),
    b = project(t);
  a.run(create);
  b.write({ ...a.read(), version: '9.8.7' });
  const text = b.run(['doctor'], 2);
  assert.match(text, /lock: unavailable/i);
  assert.match(text, /No managed state/);
  const report = JSON.parse(b.run(['doctor', '--json'], 2));
  assert.equal(report.status, 'unavailable');
  assert.deepEqual(
    report.diagnostics.map((d) => d.code),
    ['NO_STATE', 'PROJECT_LOCK'],
  );
});

test('a backup follows alternate casing only for the same directory', (t) => {
  const { cwd, dest, run, state } = project(t, '.agents/skills');
  run(create);
  const alias = path.join(cwd, '.Agents/Skills');
  if (fs.existsSync(alias) && fs.statSync(alias).ino === fs.statSync(dest).ino) {
    for (const args of [
      ['doctor', '--json'],
      ['rollback', '--dry-run'],
    ]) {
      const result = spawnSync(
        process.execPath,
        [cli, ...args, '--destination', alias],
        {
          cwd,
          encoding: 'utf8',
          env: { ...process.env, HOME: path.join(cwd, 'home') },
        },
      );
      assert.equal(result.status, 0, result.stdout + result.stderr);
    }
  }
  const managed = JSON.parse(fs.readFileSync(state));
  const backup = path.join(path.dirname(dest), managed.previous.path);
  const snapshot = JSON.parse(fs.readFileSync(backup));
  snapshot.destination = 'other';
  fs.writeFileSync(backup, JSON.stringify(snapshot));
  managed.previous.digest = hash(fs.readFileSync(backup));
  fs.writeFileSync(state, JSON.stringify(managed));
  fs.mkdirSync(path.join(path.dirname(dest), 'other'));
  const saved = tree(cwd);
  assert.match(run(['rollback'], 1), /Invalid snapshot identity/);
  assert.deepEqual(tree(cwd), saved);
});

function pinnedGuidance(t) {
  const {run, cwd, file, state, dest} = project(t);
  run(['install', '--profile', 'core', '--write-lock']);
  const before = tree(cwd);
  const preview = ['update', '--repin', '--profile', 'full'];
  const action = "panda-suite " + preview.join(' ') + " --destination '" + dest + "' --dry-run";
  for (const [args, exit] of [[['doctor','--adlc'],1], [['suggest','performance'],0]]) {
    const {data} = JSON.parse(run([...args, '--json'], exit));
    const remedy = data.remedy ?? data.candidates[0].remedy;
    assert.ok(remedy.includes(action), remedy);
    assert.ok(run(args, exit).includes(action));
    assert.equal(JSON.parse(run([...preview, '--dry-run'])).lock.action, 'replace');
    assert.deepEqual(tree(cwd), before);
  }
  const config = path.join(cwd, '.panda/config.json');
  fs.writeFileSync(config, JSON.stringify({schema_version: 1, profile: 'core', adr_dir: '.panda'}));
  assert.doesNotMatch(run(['suggest', 'performance']), /--dry-run/);
  assert.doesNotMatch(run(['doctor', '--adlc'], 1), /--dry-run/);
  fs.unlinkSync(config);
  const old = JSON.parse(fs.readFileSync(state));
  const name = Object.keys(old.skills)[0];
  old.skills[name].installedVersion = null;
  fs.writeFileSync(state, JSON.stringify(old));
  const pin = fs.readFileSync(file);
  const inode = fs.statSync(path.join(dest, name)).ino;
  const read = () => JSON.parse(fs.readFileSync(state));
  assert.deepEqual(JSON.parse(run(['update', '--dry-run'])).refresh, [name]);
  run(['update']);
  run(['doctor', '--json']);
  assert.equal(read().skills[name].installedVersion, require('../package.json').version);
  assert.equal(fs.statSync(path.join(dest, name)).ino, inode);
  const updated = tree(cwd);
  run(['update']);
  assert.deepEqual(tree(cwd), updated);
  run(['rollback']);
  assert.deepEqual(read().skills, old.skills);
  assert.deepEqual(fs.readFileSync(file), pin);
  run(['update']);
  fs.writeFileSync(file, '{}');
  assert.doesNotMatch(run(['suggest', 'performance']), /--dry-run/);
}

test('recorded predecessors match their verified release snapshots', () => {
  const { released } = require('../bin/selection-lock');
  const { legacy } = require('../bin/skill-contract.json');
  assert.deepEqual(Object.keys(released).sort(), ['2.2.0', '2.3.0']);
  for (const [version, entry] of Object.entries(released)) {
    const snapshot = require('./fixtures/releases/v' + version + '.json');
    assert.equal(snapshot.version, version);
    for (const key of ['commit', 'inventory_sha256']) assert.equal(entry[key], snapshot[key]);
    assert.deepEqual(entry.profiles, snapshot.profiles);
    assert.deepEqual(Object.keys(legacy['v' + version]).sort(), Object.keys(snapshot.modes).sort());
  }
});

test('a pin that already covers the need is never offered a repin', (t) => {
  const { run, cwd, file, dest, write, read } = project(t);
  run(['install', '--profile', 'full', '--write-lock']);
  const lock = read();
  const fresh = project(t);
  fresh.write(lock);
  const before = tree(fresh.cwd);
  for (const [args, exit] of [[['doctor', '--adlc'], 1], [['suggest', 'performance'], 0]]) {
    const { data } = JSON.parse(fresh.run([...args, '--json'], exit));
    const remedy = data.remedy ?? data.candidates[0].remedy;
    assert.ok(remedy.includes("panda-suite install --destination '" + fresh.dest + "' --dry-run"), remedy);
    assert.doesNotMatch(remedy, /repin/);
    assert.ok(fresh.run(args, exit).includes("panda-suite install --destination '"));
  }
  assert.deepEqual(tree(fresh.cwd), before);
  JSON.parse(fresh.run(['install', '--dry-run', '--write-lock']));
  assert.deepEqual(tree(fresh.cwd), before);
  fresh.run(['install']);
  assert.equal(JSON.parse(fresh.run(['doctor', '--adlc', '--json'])).status, 'ok');

  // The pin covers the need, but an extra managed skill makes the plain update fail.
  const extra = project(t);
  extra.run(['install', '--skill', 'panda-logo']);
  extra.write({ ...lock, selector: { names: ['panda-perf'] }, skills: { 'panda-perf': lock.skills['panda-perf'] } });
  extra.run(['update', '--dry-run'], 1);
  assert.equal(JSON.parse(extra.run(['suggest', 'performance', '--json'])).data.candidates[0].health, 'missing');
  assert.doesNotMatch(extra.run(['suggest', 'performance']), /--dry-run/);

  // Preflight failures stop at advice: no command to copy, nothing written.
  fs.appendFileSync(path.join(dest, 'panda-perf/SKILL.md'), 'local edit');
  const spoiled = () => {
    const saved = tree(cwd);
    for (const [args, exit] of [[['doctor', '--adlc'], 1], [['suggest', 'performance'], 1]])
      assert.doesNotMatch(run(args, exit), /--dry-run/);
    assert.deepEqual(tree(cwd), saved);
  };
  spoiled();
  write({ ...lock, commit: 'a'.repeat(40) });
  spoiled();
  assert.ok(fs.existsSync(file));
});
