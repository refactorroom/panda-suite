'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { execFileSync, spawnSync } = require('node:child_process');

const releaseHash = '863e2e67f1bb6a80baaac5203bbb495b2acde0a1ea8f80164fd4b5996b332af2';
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));

function files(dir) {
  const result = {};
  for (const name of fs.readdirSync(dir, { recursive: true })) {
    const file = path.join(dir, name);
    const stat = fs.lstatSync(file);
    if (stat.isDirectory()) continue;
    assert.ok(stat.isFile(), file);
    result[name.split(path.sep).join('/')] = hash(fs.readFileSync(file));
  }
  return result;
}

function unpack(root, name, bytes) {
  const dir = path.join(root, name);
  fs.mkdirSync(dir);
  execFileSync('tar', ['-xzf', '-', '-C', dir], { input: bytes });
  const bin = path.join(dir, 'package/bin');
  return { cli: path.join(bin, 'panda-suite.js'), inventory: read(path.join(bin, 'skill-inventory.json')) };
}

function consumer(pkg, cwd, env) {
  function run(args, exit = 0) {
    const r = spawnSync(process.execPath, [pkg.cli, ...args], { cwd, env, encoding: 'utf8' });
    assert.equal(r.status, exit, [args.join(' '), r.stderr, r.stdout].join('\n'));
    return r.stdout;
  }
  function report(args, status = 'ok', exit = 0) {
    const obj = JSON.parse(run([...args, '--json'], exit));
    assert.equal(obj.schema_version, 1);
    assert.equal(obj.command, args[0]);
    assert.equal(obj.status, status);
    assert.ok(Array.isArray(obj.diagnostics));
    assert.ok(obj.data && typeof obj.data === 'object');
    return obj;
  }
  return { run, report };
}

function profiles(cli) {
  const rows = cli.report(['profiles', 'list']).data.profiles;
  assert.equal(rows.length, 5);
  return Object.fromEntries(rows.map(({ name, members, count }) => {
    assert.equal(count, members.length);
    return [name, members];
  }));
}

function installed(cli, dest, names, inventory) {
  const { data } = cli.report(['doctor', '--destination', dest]);
  assert.deepEqual(data.managed, [...names].sort());
  assert.deepEqual(data.drift, []);
  for (const name of names) assert.deepEqual(files(path.join(dest, name)), inventory[name], name);
}

const previousHash = 'c7ecf1d1bd310357b0974f128d5a1f907c24f5deaeb8b42ea5253f47a327f780';

async function previousRelease(t, { root, current, pinPackage, groups, env }) {
  if (process.env.PANDA_PREVIOUS_TGZ === undefined) {
    t.diagnostic('Set PANDA_PREVIOUS_TGZ for the v2.3.0 compatibility lane.');
    return;
  }
  const archive = fs.readFileSync(process.env.PANDA_PREVIOUS_TGZ);
  assert.equal(hash(archive), previousHash, 'Unexpected v2.3.0 archive');
  t.diagnostic('Previous SHA-256 ' + hash(archive));
  const prior = unpack(root, 'previous', archive);
  const snapshot = require('./fixtures/releases/v2.3.0.json');
  const index = read(path.join(path.dirname(prior.cli), 'release-index.json'));
  for (const key of ['version', 'commit', 'inventory_sha256'])
    assert.equal(index[key], snapshot[key], key);
  const previous = profiles(consumer(prior, root, env));
  const registry = { schema_version: 1, profiles: snapshot.profiles };
  for (const [profile, members] of Object.entries(previous)) {
    assert.deepEqual(require('../bin/profiles').resolveProfile(registry, profile, previous.full), members);
  }
  const selection = {
    core: ['--profile', 'core'],
    full: ['--profile', 'full'],
    custom: ['--skill', 'panda-lead', '--skill', 'panda-clean'],
  };
  const custom = ['panda-clean', 'panda-lead'];
  const setup = name => {
    const dir = path.join(root, name);
    fs.mkdirSync(dir);
    const dest = path.join(dir, '.agents/skills');
    const args = ['--destination', dest];
    const lock = path.join(dir, '.panda/skills-lock.json');
    const local = pkg => consumer(pkg, dir, { ...env, PATH: '' });
    return { dir, dest, args, lock, old: local(prior), next: local(pinPackage), source: local(current) };
  };
  function projectFiles(dir) {
    const inputs = [
      ['.panda/config.json', JSON.stringify({ schema_version: 1, profile: 'core' })],
      ['AGENTS.md', 'user instructions'],
      ['.codex/hooks.json', '{}'],
      ['.codex/panda-quoted.cjs', 'throw Error("must not run")'],
      ['.agents/skills/external/keep.md', 'unmanaged'],
    ];
    for (const [name, content] of inputs) {
      fs.mkdirSync(path.dirname(path.join(dir, name)), { recursive: true });
      fs.writeFileSync(path.join(dir, name), content);
    }
    return () => {
      for (const [name, content] of inputs)
        assert.equal(fs.readFileSync(path.join(dir, name), 'utf8'), content);
    };
  }

  await t.test('v2.3.0 plain updates preserve core, full, custom and local edits', () => {
    // Exercise the real released CLI in a home containing only a mismatched runtime.
    const platform = process.platform + '-' + process.arch;
    const stale = path.join(root, '.panda-suite/validators/2.2.0', platform);
    fs.mkdirSync(path.join(stale, 'bin'), { recursive: true });
    fs.writeFileSync(path.join(stale, 'runtime.json'), JSON.stringify({ version: '2.2.0', platform }));
    fs.writeFileSync(path.join(stale, 'run.py'), '');
    const sentinel = path.join(stale, 'spawned');
    fs.writeFileSync(path.join(stale, 'bin/python3.12'),
      '#!/bin/sh\n: > "${0%/*}/../spawned"\nexit 1\n', { mode: 0o755 });
    const demo = setup('stale-validator');
    demo.old.run(['install', '--profile', 'core', ...demo.args]);
    demo.old.run(['update', '--profile', 'full', ...demo.args]);
    installed(demo.old, demo.dest, previous.full, prior.inventory);
    demo.old.run(['rollback', ...demo.args]);
    installed(demo.old, demo.dest, previous.core, prior.inventory);
    assert.equal(demo.old.report(['doctor', ...demo.args]).data.validator.available, false);
    assert.equal(demo.next.report(['doctor', ...demo.args]).data.validator.operational, 'unavailable');
    assert.equal(fs.existsSync(sentinel), false);

    assert.equal(previous.core.length, 8);
    assert.equal(previous.full.length, 35);
    for (const [label, selector] of Object.entries(selection)) {
      const { dir, dest, args, old, next } = setup('floating-' + label);
      const names = previous[label] ?? custom;
      old.run(['install', ...selector, ...args]);
      installed(old, dest, names, prior.inventory);
      const preserved = label === 'core' && projectFiles(dir);
      const before = files(dir);
      const { generations } = next.report(['doctor', ...args]).data;
      const preview = JSON.parse(next.run(['update', '--dry-run', ...args]));
      assert.deepEqual(preview.add, []);
      assert.deepEqual(Object.keys(generations).sort(), names);
      for (const name of names) {
        if (preview.replace.includes(name)) {
          assert.equal(generations[name], 'v2.3.0');
          assert.notDeepEqual(current.inventory[name], prior.inventory[name]);
        } else {
          assert.equal(generations[name], 'unversioned');
          assert.deepEqual(current.inventory[name], prior.inventory[name]);
          assert.ok(preview.refresh.includes(name));
        }
      }
      assert.deepEqual(files(dir), before);
      const file = path.join(dest, 'panda-lead/SKILL.md');
      const bytes = fs.readFileSync(file);
      fs.appendFileSync(file, 'user edit');
      const edited = files(dir);
      assert.equal(next.report(['doctor', ...args], 'invalid', 1).data.generations['panda-lead'], 'drift');
      next.run(['update', ...args], 1);
      assert.deepEqual(files(dir), edited);
      fs.writeFileSync(file, bytes);
      next.run(['update', ...args]);
      installed(next, dest, names, current.inventory);
      assert.equal(next.report(['doctor', ...args]).data.contract, 'current');
      if (label === 'core') {
        preserved();
        const after = files(dir);
        next.run(['update', ...args]);
        const state = read(path.join(dest, '.panda-suite-state.json'));
        const backup = path.join(dest, '..', state.previous.path);
        const archiveBytes = fs.readFileSync(backup);
        next.run(['rollback', '--dry-run', ...args]);
        assert.deepEqual(files(dir), after);
        fs.appendFileSync(backup, ' ');
        const damaged = files(dir);
        next.run(['rollback', ...args], 1);
        assert.deepEqual(files(dir), damaged);
        fs.writeFileSync(backup, archiveBytes);
        next.run(['rollback', ...args]);
        installed(old, dest, names, prior.inventory);
        preserved();
      }
    }
  });

  await t.test('genuine v2.3.0 locks require reviewed migration and verify every selected file', () => {
    const selectors = Object.fromEntries(Object.keys(previous).map(profile => [profile, ['--profile', profile]]));
    selectors.custom = selection.custom;
    selectors.all = ['--all'];
    const unchanged = 'buddhist-method';
    assert.deepEqual(current.inventory[unchanged], prior.inventory[unchanged]);
    selectors.unchanged = ['--skill', unchanged];
    for (const [label, selector] of Object.entries(selectors)) {
      const { dir, dest, args, lock, old, next, source } = setup('pinned-' + label);
      const names = label === 'unchanged' ? [unchanged] : label === 'custom' ? custom : previous[label] ?? previous.full;
      old.run(['install', ...selector, '--write-lock', ...args]);
      const pin = read(lock);
      assert.equal(pin.commit, snapshot.commit);
      assert.equal(pin.inventory_sha256, snapshot.inventory_sha256);
      assert.deepEqual(Object.keys(pin.skills), names);
      const replay = setup('replay-' + label);
      fs.mkdirSync(path.dirname(replay.lock));
      fs.copyFileSync(lock, replay.lock);
      replay.old.run(['install', ...replay.args]);
      installed(replay.old, replay.dest, names, pin.skills);
      assert.deepEqual(read(replay.lock), pin);

      const preserved = label === 'core' && projectFiles(dir);
      const saved = files(dir);
      next.run(['update', ...args], 1);
      assert.equal(next.report(['doctor', ...args], 'unavailable', 2).data.checks.lock.status, 'unavailable');
      if (current.cli !== pinPackage.cli) source.run(['update', '--repin', ...args], 1);
      assert.deepEqual(files(dir), saved);
      if (label === 'core') {
        const raw = fs.readFileSync(lock);
        for (const mutate of [
          x => { x.commit = 'a'.repeat(40); },
          x => { x.inventory_sha256 = 'f'.repeat(64); },
          x => { x.skills['panda-plan']['SKILL.md'] = '0'.repeat(64); },
          x => { delete x.skills['panda-plan']; },
          x => { x.selector.profile = 'full'; },
          x => { x.selector.profile = 'unknown'; },
          x => { x.skills['panda-write'] = prior.inventory['panda-write']; },
        ]) {
          const invalid = structuredClone(pin);
          mutate(invalid);
          fs.writeFileSync(lock, JSON.stringify(invalid));
          const tampered = files(dir);
          next.run(['update', '--repin', ...args], 1);
          assert.deepEqual(files(dir), tampered);
        }
        fs.writeFileSync(lock, raw);
      }
      const preview = JSON.parse(next.run(['update', '--repin', '--dry-run', ...args]));
      assert.equal(preview.lock.action, 'replace');
      assert.deepEqual(preview.lock.before, pin);
      const after = preview.lock.after;
      assert.equal(after.version, require('../package.json').version);
      assert.deepEqual(after.selector, pin.selector);
      const expected = groups[label] ?? names;
      assert.deepEqual(Object.keys(after.skills), expected);
      for (const name of expected) assert.deepEqual(after.skills[name], current.inventory[name]);
      assert.deepEqual(files(dir), saved);
      next.run(['update', '--repin', ...args]);
      assert.deepEqual(read(lock), after);
      installed(next, dest, expected, current.inventory);
      const applied = files(dir);
      next.run(['update', ...args]);
      assert.deepEqual(files(dir), applied);
      if (label === 'core' || label === 'unchanged') {
        const pinnedBytes = fs.readFileSync(lock);
        next.run(['rollback', ...args]);
        assert.deepEqual(fs.readFileSync(lock), pinnedBytes);
        for (const name of names) assert.deepEqual(files(path.join(dest, name)), prior.inventory[name]);
        if (label === 'core') {
          preserved();
          assert.equal(next.report(['doctor', ...args], 'invalid', 1).data.checks.lock.status, 'mismatch');
        } else {
          const { data } = next.report(['doctor', ...args]);
          assert.equal(data.generations[unchanged], 'unversioned');
          assert.equal(data.checks.lock.status, 'ok');
        }
      }
    }
  });

  await migrationGuides(t, { root, env, prior, original: previous, current, groups, version: '2.4.0' });
}

async function migrationGuides(t, { root, env, prior, original, current, groups, version }) {
  for (const [language, goal] of [['EN', 'review the diff'], ['TH', 'ช่วยตรวจโค้ด']]) {
    const name = version === '2.4.0' ? ' migration from v2.3.0 core' : ' migration from the original core profile';
    await t.test(language + name, () => {
      const dir = path.join(root, language + '-' + version);
      const folder = '.agents/skills';
      const target = path.join(dir, folder);
      fs.mkdirSync(dir);
      const local = consumer(current, dir, { ...env, PATH: '' });
      const old = consumer(prior, dir, { ...env, PATH: '' });
      old.run(['install', '--profile', 'core', '--destination', target]);
      installed(old, target, original.core, prior.inventory);
      const config = path.join(dir, '.panda/config.json');
      fs.mkdirSync(path.dirname(config));
      fs.writeFileSync(config, '{"schema_version":1,"profile":"core"}\n');
      fs.writeFileSync(path.join(dir, 'AGENTS.md'), 'project instructions');
      const preserved = () => [config, path.join(dir, 'AGENTS.md')].map(f => hash(fs.readFileSync(f)));
      const saved = preserved();
      const notes = fs.readFileSync(path.join(__dirname, '../docs/v' + version + '.md'), 'utf8');
      const section = notes.split('## ' + language + ' · ')[1].split('\n## ')[0];
      const lines = [...section.matchAll(/^```sh\n([\s\S]*?)^```$/gm)]
        .flatMap(m => m[1].trim().split('\n'));

      // Require the documented order and literal arguments. Never evaluate Markdown as shell.
      function step(args, exit = 0, client = local) {
        const argv = [...args, '--destination', folder];
        const cli = client === local ? 'CLI' : 'OLD_CLI';
        const line = 'node "$' + cli + '" ' + argv.map(a => a === goal ? '"' + a + '"' : a).join(' ');
        assert.equal(lines.shift(), line);
        const readonly = args.includes('--dry-run') || ['doctor', 'suggest'].includes(args[0]);
        const before = readonly && files(dir);
        const output = client.run(argv, exit);
        if (readonly) assert.deepEqual(files(dir), before);
        assert.deepEqual(preserved(), saved);
        return output;
      }
      const status = ['doctor', '--json'];
      if (version === '2.4.0') {
        assert.deepEqual(JSON.parse(step(status, 0, old)).data.managed, original.core);
        const { data } = JSON.parse(step(status));
        assert.equal(data.generations['panda-lead'], 'v2.3.0');
        assert.deepEqual(data.drift, []);
      }
      assert.deepEqual(JSON.parse(step(['update', '--dry-run'])).add, []);
      step(['update']);
      installed(local, target, original.core, current.inventory);
      if (version === '2.4.0') {
        const { data } = JSON.parse(step(status));
        assert.equal(data.contract, 'current');
        assert.equal(data.validator.operational, 'unavailable');
      }
      const [choice] = JSON.parse(step(['suggest', goal, '--json'])).data.candidates;
      assert.equal(choice.name, 'panda-review');
      assert.equal(choice.health, 'healthy');
      const gates = ['doctor', '--adlc', '--json'];
      const blocked = JSON.parse(step(gates, 1)).data.gates;
      assert.ok(blocked.some(g => g.blocked));
      const expand = ['update', '--profile', 'full'];
      assert.deepEqual(JSON.parse(step([...expand, '--dry-run'])).add,
        groups.full.filter(name => !groups.core.includes(name)));
      step(expand);
      installed(local, target, groups.full, current.inventory);
      assert.ok(JSON.parse(step(gates)).data.gates.every(g => !g.blocked));
      step(['rollback', '--dry-run']);
      step(['rollback']);
      assert.equal(JSON.parse(step(['doctor', '--json'])).status, 'ok');
      installed(local, target, groups.core, current.inventory);
      assert.deepEqual(lines, []);
    });
  }
}

test('packed CLI consumer contract', async t => {
  const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'panda-consumer-')));
  t.after(() => {
    if (t.passed) fs.rmSync(root, { recursive: true, force: true });
    else t.diagnostic('Retained failed consumer fixture at ' + root);
  });
  const env = {
    HOME: root,
    PATH: process.env.PATH,
    PANDA_SUITE_SKIP_UPDATE_CHECK: '1',
    npm_config_offline: 'true',
    npm_config_cache: path.join(root, 'cache'),
  };
  const { verifiedCandidate, checkIdentity } = require('./candidate-package');
  const supplied = verifiedCandidate();
  let bytes = supplied;
  if (supplied) {
    assert.ok(process.env.PANDA_PREVIOUS_TGZ && process.env.PANDA_BASE_TGZ,
      'Final consumer checks require both predecessor packages');
  } else {
    const [pack] = JSON.parse(execFileSync('npm', [
      'pack', '--offline', '--ignore-scripts', '--json', '--pack-destination', root,
    ], { env, cwd: path.resolve(__dirname, '..') }));
    bytes = fs.readFileSync(path.join(root, pack.filename));
  }
  t.diagnostic('Candidate SHA-256 ' + hash(bytes));
  const current = unpack(root, 'current', bytes);
  if (supplied) checkIdentity(path.dirname(current.cli));
  assert.deepEqual(current.inventory, require('../bin/skill-inventory.json'));
  const app = path.join(root, 'project');
  fs.mkdirSync(app);
  const cli = consumer(current, app, env);
  const pinPackage = supplied ? current : { ...current, cli: require('./cli-fixture').pinned(t, current.cli) };
  const groups = profiles(cli);
  const dest = path.join(app, '.agents/skills');
  const at = ['--destination', dest];

  await t.test('selectors, diagnostics, preview and both unattended stubs', () => {
    for (const flag of ['--help', '-h']) assert.match(cli.run([flag]), /Usage: panda-suite/);
    assert.match(cli.run(['init', '--dry-run']), /Profile core default/);
    assert.equal(cli.report(['doctor', ...at], 'invalid', 1).diagnostics[0].code, 'NO_STATE');
    assert.equal(cli.report(['explain', 'unknown'], 'invalid', 1).diagnostics[0].code, 'UNKNOWN_SKILL');
    assert.equal(cli.report(['doctor', '--json'], 'error', 2).diagnostics[0].code, 'USAGE');
    for (const args of [['plan', 'p'], ['checkpoint', 'c', '--plan', 'p'], ['worker', 'w', '--parent', 'a']])
      assert.equal(cli.report(['validate', ...args, '--root', app], 'unavailable', 2).diagnostics[0].code, 'UNAVAILABLE');
    for (const args of [
      ['install'], ['install', '--all', '--profile', 'core'], ['install', '--skill', 'missing'],
      ['install', '--profile', 'missing'], ['install', '--all', '--all'],
      ['init', '--yes', '--non-interactive'], ['init', '--stub', '../invalid'],
    ]) cli.run([...args, '--dry-run', ...at], 1);
    const preview = args => JSON.parse(cli.run(['install', ...args, '--dry-run', ...at])).add;
    assert.deepEqual(preview(['--all']), groups.full);
    assert.deepEqual(preview(['--profile', 'core']), groups.core);
    assert.deepEqual(preview(['--skill', 'panda-test', '--skill', 'panda-plan']), ['panda-plan', 'panda-test']);
    assert.deepEqual(fs.readdirSync(app), []);
    for (const [flag, stub] of [['--yes', 'AGENTS.md'], ['--non-interactive', 'CLAUDE.md']]) {
      cli.run(['init', flag, '--profile', 'core', '--stub', stub, ...at]);
      installed(cli, dest, groups.core, current.inventory);
      const file = path.join(app, stub);
      assert.ok(fs.statSync(file).size);
      fs.writeFileSync(file, 'user instructions');
      cli.run(['init', flag, '--stub', stub, ...at]);
      assert.equal(fs.readFileSync(file, 'utf8'), 'user instructions');
    }
    cli.run(['doctor', ...at]);
  });

  await t.test('project lock replays every packed file including the restored .gitignore', () => {
    const cli = consumer(pinPackage, app, env);
    const rootA = path.join(root,'pinned-a');
    const rootB = path.join(root,'pinned-b');
    const lock = dir => path.join(dir,'.panda/skills-lock.json');
    const folder = dir => path.join(dir,'.agents/skills');
    cli.run(['install','--all','--write-lock','--destination',folder(rootA)]);
    const pin = read(lock(rootA));
    assert.deepEqual(pin.selector,{all:true});
    assert.deepEqual(pin.skills,current.inventory);
    fs.mkdirSync(path.dirname(lock(rootB)),{recursive:true});
    fs.copyFileSync(lock(rootA),lock(rootB));
    cli.run(['install','--destination',folder(rootB)]);
    for (const project of [rootA,rootB]) {
      installed(cli,folder(project),groups.full,pin.skills);
      assert.deepEqual(read(lock(project)),pin);
    }
    const source = path.join(path.dirname(pinPackage.cli),'../skills/panda-plan/SKILL.md');
    const saved = fs.readFileSync(source);
    const fresh = path.join(root,'bad-payload');
    try {
      fs.appendFileSync(source,'unexpected');
      cli.run(['install','--write-lock','--profile','core','--destination',folder(fresh)],1);
      assert.ok(!fs.existsSync(fresh));
    } finally {
      fs.writeFileSync(source,saved);
    }
  });

  await t.test('every skill installs alone without a host or optional runtime', () => {
    assert.deepEqual(Object.fromEntries(Object.entries(groups).map(([k, v]) => [k, v.length])),
      { core: 8, architect: 14, security: 5, 'docs-brand': 4, full: 35 });
    assert.deepEqual(groups.full, Object.keys(current.inventory).sort());
    const standalone = consumer(current, app, { ...env, PATH: '' });
    for (const name of groups.full) {
      const folder = path.join(root, 'single', name);
      standalone.run(['install', '--skill', name, '--destination', folder]);
      installed(standalone, folder, [name], current.inventory);
      assert.deepEqual(fs.readdirSync(folder).sort(), ['.panda-suite-state.json', name]);
      const info = standalone.report(['explain', name, '--destination', folder]).data;
      assert.equal(info.name, name);
      assert.equal(info.managed, true);
    }
  });

  await previousRelease(t, { root, current, pinPackage, groups, env });
  if (process.env.PANDA_BASE_TGZ === undefined) {
    t.diagnostic('Candidate only. Set PANDA_BASE_TGZ for the v2.2.0 compatibility lane.');
  } else {
    const archive = fs.readFileSync(process.env.PANDA_BASE_TGZ);
    t.diagnostic('Base SHA-256 ' + hash(archive));
    assert.equal(hash(archive), releaseHash, 'Unexpected v2.2.0 archive');
    const prior = unpack(root, 'released', archive);
    const old = consumer(prior, app, env);
    const original = profiles(old);
    assert.equal(original.full.length, 31);
    assert.deepEqual(groups.full.filter(name => !original.full.includes(name)).sort(),
      ['panda-correct', 'panda-design', 'panda-examine', 'panda-verify-bootstrap']);
    await t.test('a synthetic v2.2.0 lock requires reviewed migration and survives managed rollback', () => {
      const cli = consumer(pinPackage, app, env);
      const dir=path.join(root,'legacy-project');
      const target=path.join(dir,'.agents/skills');
      const args=['--destination',target];
      old.run(['install','--all',...args]);
      const file=path.join(dir,'.panda/skills-lock.json');
      fs.mkdirSync(path.dirname(file));
      const lock={
        schema_version:1,package:'panda-suite',version:'2.2.0',
        commit:'8155cf9b171bdfdbf357257725a1e04fc0cd07c4',
        inventory_sha256:hash(fs.readFileSync(path.join(path.dirname(prior.cli),'skill-inventory.json'))),
        selector:{all:true},skills:prior.inventory,
      };
      fs.writeFileSync(file,JSON.stringify(lock));
      const before=files(dir);
      cli.run(['update',...args],1);
      assert.equal(cli.report(['doctor',...args],'unavailable',2).data.checks.lock.status,'unavailable');
      const view=JSON.parse(cli.run(['update','--repin','--dry-run',...args]));
      assert.deepEqual(view.lock.before,lock);
      assert.equal(view.add.length,4);
      assert.deepEqual(view.lock.after.skills,current.inventory);
      assert.deepEqual(before,files(dir));
      cli.run(['update','--repin',...args]);
      installed(cli,target,groups.full,current.inventory);
      const pinned=fs.readFileSync(file);
      cli.run(['rollback',...args]);
      installed(old,target,original.full,prior.inventory);
      assert.deepEqual(fs.readFileSync(file),pinned);
      assert.equal(cli.report(['doctor',...args],'invalid',1).data.checks.lock.status,'mismatch');
      cli.run(['update',...args]);
      installed(cli,target,groups.full,current.inventory);
      assert.deepEqual(fs.readFileSync(file),pinned);
    });

    for (const [group, names] of Object.entries(original)) {
      for (const name of names) assert.ok(groups[group].includes(name), group + '/' + name);
    }

    await migrationGuides(t, { root, env, prior, original, current, groups, version: '2.3.0' });

    await t.test('plain update keeps a custom selection outside the default profile', () => {
      const folder = path.join(root, 'custom');
      const target = ['--destination', folder];
      const names = ['panda-plan', 'panda-clean'];
      old.run(['install', '--skill', names[0], '--skill', names[1], ...target]);
      installed(old, folder, names, prior.inventory);
      cli.run(['update', ...target]);
      installed(cli, folder, names, current.inventory);
      cli.run(['rollback', ...target]);
      installed(old, folder, names, prior.inventory);
    });

    await t.test('plain update preserves old full selection and restores exact released bytes', () => {
      const folder = path.join(root, 'upgrade');
      const target = ['--destination', folder];
      const state = path.join(folder, '.panda-suite-state.json');
      old.run(['install', '--all', ...target]);
      const names = original.full;
      installed(old, folder, names, prior.inventory);
      fs.mkdirSync(path.join(folder, 'unmanaged'));
      fs.writeFileSync(path.join(folder, 'unmanaged/keep'), 'private');
      const before = files(folder);
      const originalState = read(state);
      const preview = JSON.parse(cli.run(['update', '--dry-run', ...target]));
      assert.deepEqual(preview.add, []);
      assert.ok(preview.replace.length);
      assert.deepEqual(files(folder), before);
      cli.run(['update', ...target]);
      installed(cli, folder, names, current.inventory);
      assert.deepEqual(fs.readdirSync(folder).sort(), [...names, 'unmanaged', path.basename(state)].sort());
      const updated = files(folder);
      const { previous } = read(state);
      assert.equal(previous.path, '.panda-suite-' + previous.id + '.json');
      assert.equal(path.basename(previous.path), previous.path);
      const backup = path.join(root, previous.path);
      const saved = fs.readFileSync(backup);
      assert.equal(hash(saved), previous.digest);
      const keep = path.join(folder, 'unmanaged/keep');
      assert.equal(fs.readFileSync(keep, 'utf8'), 'private');
      t.diagnostic('Rollback archive SHA-256 ' + hash(saved));
      cli.run(['update', ...target]);
      cli.run(['rollback', '--dry-run', ...target]);
      assert.deepEqual(files(folder), updated);
      assert.deepEqual(fs.readFileSync(backup), saved);
      fs.appendFileSync(backup, ' ');
      assert.equal(cli.report(['doctor', ...target], 'invalid', 1).diagnostics[0].code, 'ARCHIVE');
      cli.run(['rollback', ...target], 1);
      assert.deepEqual(files(folder), updated);
      assert.deepEqual(fs.readFileSync(backup), Buffer.concat([saved, Buffer.from(' ')]));
      fs.writeFileSync(backup, saved);
      cli.run(['rollback', ...target]);
      installed(old, folder, names, prior.inventory);
      installed(cli, folder, names, prior.inventory);
      assert.equal(cli.report(['doctor', ...target]).data.contract, 'v2.2.0');
      assert.equal(cli.report(['explain', 'panda-lead', ...target]).data.installedContract, 'v2.2.0');
      const restored = files(folder);
      // A restore assigns a new transaction ID and consumes the one-generation backup.
      for (const snapshot of [before, restored]) delete snapshot[path.basename(state)];
      assert.deepEqual(restored, before);
      const rollbackState = read(state);
      assert.deepEqual(rollbackState.skills, originalState.skills);
      assert.equal(rollbackState.packageVersion, originalState.packageVersion);
      assert.equal(rollbackState.previous, null);
      assert.equal(fs.existsSync(backup), false);
      cli.run(['rollback', ...target], 1);
      cli.run(['update', '--profile', 'full', ...target]);
      installed(cli, folder, groups.full, current.inventory);
      assert.equal(fs.readFileSync(path.join(folder, 'unmanaged/keep'), 'utf8'), 'private');
      cli.run(['rollback', ...target]);
      assert.ok(!fs.existsSync(path.join(folder, 'panda-design')));
      assert.ok(!fs.existsSync(path.join(folder, 'panda-correct')));
      assert.ok(!fs.existsSync(path.join(folder, 'panda-examine')));
      assert.ok(!fs.existsSync(path.join(folder, 'panda-verify-bootstrap')));
      assert.equal(fs.readFileSync(keep, 'utf8'), 'private');
      installed(old, folder, names, prior.inventory);
    });
  }
});
