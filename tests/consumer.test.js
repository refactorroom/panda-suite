'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { execFileSync, spawnSync } = require('node:child_process');

const releaseHash = '863e2e67f1bb6a80baaac5203bbb495b2acde0a1ea8f80164fd4b5996b332af2';
const previousHash = 'c7ecf1d1bd310357b0974f128d5a1f907c24f5deaeb8b42ea5253f47a327f780';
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
  const [pack] = JSON.parse(execFileSync('npm', [
    'pack', '--offline', '--ignore-scripts', '--json', '--pack-destination', root,
  ], { env, cwd: path.resolve(__dirname, '..') }));
  const bytes = fs.readFileSync(path.join(root, pack.filename));
  t.diagnostic('Candidate SHA-256 ' + hash(bytes));
  const current = unpack(root, 'current', bytes);
  assert.deepEqual(current.inventory, require('../bin/skill-inventory.json'));
  const { version } = require('../package.json');
  current.commit = require('../bin/release-index.json').commit;
  const app = path.join(root, 'project');
  fs.mkdirSync(app);
  const cli = consumer(current, app, env);
  const pinPackage = { ...current, cli: require('./cli-fixture').pinned(t, current.cli) };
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
    await t.test('a v2.2.0 lock requires reviewed migration and survives managed rollback', () => {
      const cli = consumer(pinPackage, app, env);
      const dir=path.join(root,'legacy-project');
      const target=path.join(dir,'.agents/skills');
      const args=['--destination',target];
      old.run(['install','--all',...args]);
      const file=path.join(dir,'.panda/skills-lock.json');
      fs.mkdirSync(path.dirname(file));
      // Synthetic. The published v2.2.0 CLI could not issue a lock.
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
      // Each selector expands with the v2.2.0 profiles. The new members were never in that release.
      const pick=names=>Object.fromEntries(names.map(name=>[name,prior.inventory[name]]));
      for (const [selector,names] of [
        [{profile:'full'},original.full],[{profile:'core'},original.core],[{names:['panda-clean','panda-plan']},['panda-clean','panda-plan']],
      ]) {
        const pin={...lock,selector,skills:pick(names)};
        fs.writeFileSync(file,JSON.stringify(pin));
        assert.deepEqual(JSON.parse(cli.run(['update','--repin','--dry-run',...args])).lock.before,pin);
        fs.writeFileSync(file,JSON.stringify({...pin,skills:{...pin.skills,'panda-design':current.inventory['panda-design']}}));
        cli.run(['update','--repin','--dry-run',...args],1);
      }
      fs.writeFileSync(file,JSON.stringify(lock));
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

    for (const [language, goal] of [['EN', 'review the diff'], ['TH', 'ช่วยตรวจโค้ด']]) {
      await t.test(language + ' migration from the original core profile', () => {
        const dir = path.join(root, language);
        const folder = '.agents/skills';
        const target = path.join(dir, folder);
        fs.mkdirSync(dir);
        const local = consumer(current, dir, { ...env, PATH: '' });
        old.run(['install', '--profile', 'core', '--destination', target]);
        installed(old, target, original.core, prior.inventory);
        const config = path.join(dir, '.panda/config.json');
        fs.mkdirSync(path.dirname(config));
        fs.writeFileSync(config, '{"schema_version":1,"profile":"core"}\n');
        fs.writeFileSync(path.join(dir, 'AGENTS.md'), 'project instructions');
        const preserved = () => [config, path.join(dir, 'AGENTS.md')].map(f => hash(fs.readFileSync(f)));
        const saved = preserved();
        const notes = fs.readFileSync(path.join(__dirname, '../docs/v2.3.0.md'), 'utf8');
        const section = notes.split('## ' + language + ' · ')[1].split('\n## ')[0];
        const lines = [...section.matchAll(/^```sh\n([\s\S]*?)^```$/gm)]
          .flatMap(m => m[1].trim().split('\n'));

        // Require the documented order and literal arguments. Never evaluate Markdown as shell.
        function step(args, exit = 0) {
          const argv = [...args, '--destination', folder];
          const line = 'node "$CLI" ' + argv.map(a => a === goal ? '"' + a + '"' : a).join(' ');
          assert.equal(lines.shift(), line);
          const readonly = args.includes('--dry-run') || ['doctor', 'suggest'].includes(args[0]);
          const before = readonly && files(dir);
          const output = local.run(argv, exit);
          if (readonly) assert.deepEqual(files(dir), before);
          assert.deepEqual(preserved(), saved);
          return output;
        }
        assert.deepEqual(JSON.parse(step(['update', '--dry-run'])).add, []);
        step(['update']);
        installed(local, target, original.core, current.inventory);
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

  if (process.env.PANDA_PREVIOUS_TGZ === undefined) {
    t.diagnostic('Candidate only. Set PANDA_PREVIOUS_TGZ for the v2.3.0 compatibility lane.');
  } else {
    const archive = fs.readFileSync(process.env.PANDA_PREVIOUS_TGZ);
    t.diagnostic('Previous SHA-256 ' + hash(archive));
    assert.equal(hash(archive), previousHash, 'Unexpected v2.3.0 archive');
    const prior = unpack(root, 'previous', archive);
    const old = consumer(prior, app, env);
    const original = profiles(old);
    assert.deepEqual(original, groups);
    const custom = ['panda-correct', 'panda-plan'];
    const selections = [
      [['--profile', 'core'], original.core],
      [['--all'], original.full],
      [custom.flatMap(name => ['--skill', name]), custom],
    ];
    const same = name => require('node:util').isDeepStrictEqual(prior.inventory[name], current.inventory[name]);

    await t.test('v2.3.0 selections separate old bytes, stale metadata and local drift', () => {
      for (const [i, [selector, names]] of selections.entries()) {
        const parent = path.join(root, 'previous-' + i);
        const folder = path.join(parent, 'skills');
        const target = ['--destination', folder];
        const state = path.join(folder, '.panda-suite-state.json');
        fs.mkdirSync(parent);
        old.run(['install', ...selector, ...target]);
        installed(old, folder, names, prior.inventory);
        const { generations } = cli.report(['doctor', ...target]).data;
        for (const name of names)
          assert.equal(generations[name], same(name) ? 'unversioned' : 'v2.3.0', name);
        const before = files(parent);
        // Changed required skills are recognized as an older release that a plain update refreshes.
        if (names.includes('panda-lead')) {
          const { data } = JSON.parse(cli.run(['doctor', '--adlc', '--json', ...target], 1));
          assert.ok(data.remedy.includes("panda-suite update --destination '" + folder + "' --dry-run"), data.remedy);
          const [lead] = JSON.parse(cli.run(['suggest', 'coordinate', '--json', ...target])).data.candidates;
          assert.match(lead.remedy, /^panda-suite update --destination .*--dry-run$/);
        }
        const preview = () => JSON.parse(cli.run(['update', '--dry-run', ...target]));
        const { add, replace, retain, refresh = [] } = preview();
        assert.deepEqual(add, []);
        assert.deepEqual(replace, names.filter(name => !same(name)));
        assert.deepEqual(retain, names.filter(same));
        assert.deepEqual(refresh, names.filter(same));
        assert.deepEqual(files(parent), before);

        // A local edit is neither an old release nor stale metadata.
        const file = path.join(folder, names[0], 'SKILL.md');
        const saved = fs.readFileSync(file);
        fs.appendFileSync(file, 'my edit');
        const edited = files(parent);
        assert.equal(cli.report(['doctor', ...target], 'invalid', 1).data.generations[names[0]], 'drift');
        cli.run(['update', ...target], 1);
        assert.deepEqual(files(parent), edited);
        fs.writeFileSync(file, saved);

        cli.run(['update', ...target]);
        installed(cli, folder, names, current.inventory);
        assert.ok(Object.values(read(state).skills).every(row => row.installedVersion === version));
        const updated = files(parent);
        cli.run(['update', ...target]);
        assert.deepEqual(files(parent), updated);

        const backup = path.join(parent, read(state).previous.path);
        const bytes = fs.readFileSync(backup);
        fs.appendFileSync(backup, ' ');
        const damaged = files(parent);
        cli.run(['rollback', ...target], 1);
        cli.run(['update', '--profile', 'full', ...target], 1);
        assert.deepEqual(files(parent), damaged);
        fs.writeFileSync(backup, bytes);
        cli.run(['rollback', ...target]);
        installed(old, folder, names, prior.inventory);
      }
    });

    await t.test('locks issued by the released v2.3.0 CLI need a reviewed repin', () => {
      const pinned = consumer(pinPackage, app, env);
      for (const [i, [selector, names]] of selections.entries()) {
        const project = name => {
          const dir = path.join(root, name + '-' + i);
          const folder = path.join(dir, '.agents/skills');
          return { dir, folder, target: ['--destination', folder], lock: path.join(dir, '.panda/skills-lock.json') };
        };
        const a = project('issued'), b = project('replayed'), c = project('reviewed');
        old.run(['install', ...selector, '--write-lock', ...a.target]);
        const pin = read(a.lock);
        assert.deepEqual([pin.version, pin.commit], ['2.3.0', '77c9d9ca827e0a73e4d05503602c7ceb149f0d6e']);
        assert.deepEqual(Object.keys(pin.skills), [...names].sort());
        const copy = (from, to) => {
          fs.mkdirSync(path.dirname(to.lock), { recursive: true });
          fs.copyFileSync(from.lock, to.lock);
        };
        copy(a, b);
        old.run(['install', ...b.target]);
        installed(old, b.folder, names, pin.skills);

        const before = files(b.dir);
        for (const command of [['update'], ['install'], ['update', '--dry-run']])
          pinned.run([...command, ...b.target], 1);
        assert.equal(pinned.report(['doctor', ...b.target], 'unavailable', 2).data.checks.lock.status, 'unavailable');
        // Discovery never offers a command that its own preflight rejects.
        for (const [args, exit] of [[['doctor', '--adlc'], 2], [['suggest', 'performance'], 0]])
          assert.doesNotMatch(pinned.run([...args, ...b.target], exit), /--dry-run|--repin/);
        // A checkout without a release tag has no identity to put in the new lock.
        if (!current.commit) cli.run(['update', '--repin', '--dry-run', ...b.target], 1);
        const view = JSON.parse(pinned.run(['update', '--repin', '--dry-run', ...b.target]));
        assert.deepEqual(view.add, []);
        assert.deepEqual(view.replace, names.filter(name => !same(name)));
        assert.equal(view.lock.action, 'replace');
        assert.deepEqual(view.lock.before, pin);
        assert.deepEqual(view.lock.after.selector, pin.selector);
        assert.deepEqual(view.lock.after.skills,
          Object.fromEntries(names.map(name => [name, current.inventory[name]])));
        assert.deepEqual(files(b.dir), before);

        const [first] = names;
        const wrong = 'a'.repeat(64);
        for (const change of [
          { skills: { ...pin.skills, [first]: { ...pin.skills[first], 'SKILL.md': wrong } } },
          { skills: { ...pin.skills, [first]: current.inventory['panda-git'] } },
          { commit: 'a'.repeat(40) },
          { commit: '8155cf9b171bdfdbf357257725a1e04fc0cd07c4' },
          { inventory_sha256: wrong },
          { version: '2.2.0' },
          { version: '2.3.1' },
          { selector: { profile: 'security' } },
          { extra: true },
        ]) {
          fs.writeFileSync(b.lock, JSON.stringify({ ...pin, ...change }));
          const altered = files(b.dir);
          for (const flags of [[], ['--dry-run']])
            pinned.run(['update', '--repin', ...flags, ...b.target], 1);
          assert.deepEqual(files(b.dir), altered, JSON.stringify(Object.keys(change)));
        }
        copy(a, b);

        pinned.run(['update', '--repin', ...b.target]);
        assert.deepEqual(read(b.lock), view.lock.after);
        installed(pinned, b.folder, names, current.inventory);
        copy(b, c);
        pinned.run(['install', ...c.target]);
        installed(pinned, c.folder, names, current.inventory);
        assert.deepEqual(read(c.lock), view.lock.after);
        // The old package cannot replay the new lock.
        const saved = files(c.dir);
        old.run(['update', ...c.target], 1);
        assert.deepEqual(files(c.dir), saved);
      }
    });

    const guide = read(path.join(__dirname, 'fixtures/releases/upgrade-v2.4.0.json'));
    for (const language of ['EN', 'TH']) {
      await t.test(language + ' v2.4.0 guide from the released v2.3.0 package', () => {
        const notes = fs.readFileSync(path.join(__dirname, '../docs/v2.4.0.md'), 'utf8');
        const section = notes.split('## ' + language + ' · ')[1].split('\n## ')[0];
        const lines = [...section.matchAll(/^```sh\n([\s\S]*?)^```$/gm)]
          .flatMap(m => m[1].trim().split('\n'));
        const goal = guide.goals[language];
        const folder = '.agents/skills';
        const at = ['--destination', folder];
        // Run reviewed arguments only, each with its documented line. Never evaluate Markdown.
        function project(name, pkg, extra = {}) {
          const dir = path.join(root, 'guide-' + language + '-' + name);
          const target = path.join(dir, folder);
          fs.mkdirSync(path.join(dir, '.panda'), { recursive: true });
          fs.mkdirSync(path.join(dir, '.codex'));
          fs.writeFileSync(path.join(dir, '.panda/config.json'), '{"schema_version":1,"profile":"core"}\n');
          fs.writeFileSync(path.join(dir, '.codex/hooks.json'), '{"mine":true}\n');
          fs.writeFileSync(path.join(dir, 'AGENTS.md'), 'project instructions');
          const before = consumer(prior, dir, env);
          before.run(['install', '--profile', 'core', ...(extra.pinned ? ['--write-lock'] : []), ...at]);
          fs.mkdirSync(path.join(target, 'mine'));
          fs.writeFileSync(path.join(target, 'mine/keep'), 'private');
          const user = () => ['.panda/config.json', '.codex/hooks.json', 'AGENTS.md', folder + '/mine/keep']
            .map(f => hash(fs.readFileSync(path.join(dir, f))));
          const saved = user();
          const after = consumer(pkg, dir, { ...env, PATH: '' });
          function group(name) {
            return guide.steps.filter(s => s.group === name).map(({ args, exit }) => {
              assert.equal(lines.shift(), 'node "$CLI" ' + args.replace('GOAL', '"' + goal + '"') +
                ' --destination ' + folder);
              const readonly = /^(doctor|suggest)|--dry-run/.test(args);
              const state = files(dir);
              const out = after.run([...args.split(' ').map(a => (a === 'GOAL' ? goal : a)), ...at], exit);
              if (readonly) assert.deepEqual(files(dir), state, args);
              assert.deepEqual(user(), saved, args);
              return /--json|--dry-run/.test(args) && !args.startsWith('rollback') ? JSON.parse(out) : out;
            });
          }
          return { dir, target, before, after, group, saved, user };
        }

        const a = project('unpinned', current);
        const [health, preview, , advice, core] = a.group('update');
        assert.ok(Object.values(health.data.generations).includes('v2.3.0'));
        assert.deepEqual(preview.add, []);
        assert.deepEqual([...preview.replace, ...preview.refresh].sort(), groups.core);
        installed(a.after, a.target, groups.core, current.inventory);
        assert.equal(advice.data.candidates[0].name, 'panda-review');
        const missing = core.data.gates.flatMap(g => g.required).filter(s => s.health === 'missing');
        assert.deepEqual(missing.map(s => s.name),
          ['panda-brainstorm', 'panda-impact', 'panda-spec', 'panda-craft', 'panda-release']);
        const [growth, , full] = a.group('expand');
        assert.deepEqual(growth.add, groups.full.filter(name => !groups.core.includes(name)));
        installed(a.after, a.target, groups.full, current.inventory);
        assert.ok(full.data.gates.every(g => !g.blocked));
        a.group('rollback');
        installed(a.after, a.target, groups.core, current.inventory);

        // The documented way back: roll back right after the plain update, then use the old CLI.
        const b = project('restore', current);
        b.after.run(['update', ...at]);
        b.after.run(['update', ...at]);
        b.after.run(['rollback', ...at]);
        installed(b.before, b.target, groups.core, prior.inventory);
        assert.deepEqual(b.user(), b.saved);

        const c = project('pinned', pinPackage, { pinned: true });
        const [review] = c.group('repin');
        const lock = path.join(c.dir, '.panda/skills-lock.json');
        assert.deepEqual(read(lock), review.lock.after);
        installed(c.after, c.target, groups.core, current.inventory);
        assert.equal(c.group('validator')[0].data.validator.operational, 'unavailable');
        assert.deepEqual(lines, []);
      });
    }

    await t.test('repin rollback restores bytes, keeps the lock and tells drift from age', () => {
      const pinned = consumer(pinPackage, app, env);
      const aged = groups.full.filter(same).slice(0, 2);
      assert.equal(aged.length, 2);
      for (const [label, names] of [['changed', ['panda-lead', 'panda-plan']], ['aged', aged]]) {
        const dir = path.join(root, 'repin-' + label);
        const folder = path.join(dir, '.agents/skills');
        const target = ['--destination', folder];
        const lock = path.join(dir, '.panda/skills-lock.json');
        const skills = names.flatMap(name => ['--skill', name]);
        old.run(['install', ...skills, '--write-lock', ...target]);
        const original = fs.readFileSync(lock);
        fs.writeFileSync(path.join(folder, 'notes.txt'), 'mine');
        pinned.run(['update', '--repin', ...target]);
        const replaced = fs.readFileSync(lock);
        const { previous } = read(path.join(folder, '.panda-suite-state.json'));
        pinned.run(['update', ...target]);
        pinned.run(['update', '--repin', ...target]);
        assert.deepEqual(read(path.join(folder, '.panda-suite-state.json')).previous, previous);

        const backup = path.join(path.dirname(folder), previous.path);
        const archive = fs.readFileSync(backup);
        fs.writeFileSync(backup, archive.subarray(1));
        const damaged = files(dir);
        pinned.run(['rollback', ...target], 1);
        assert.deepEqual(files(dir), damaged);
        fs.writeFileSync(backup, archive);

        pinned.run(['rollback', ...target]);
        assert.deepEqual(fs.readFileSync(lock), replaced);
        assert.equal(fs.readFileSync(path.join(folder, 'notes.txt'), 'utf8'), 'mine');
        for (const name of names) assert.deepEqual(files(path.join(folder, name)), prior.inventory[name]);
        const drift = label === 'changed';
        const report = pinned.report(['doctor', ...target], drift ? 'invalid' : 'ok', drift ? 1 : 0);
        assert.equal(report.data.checks.lock.status, drift ? 'mismatch' : 'ok');
        for (const name of names)
          assert.equal(report.data.generations[name], drift ? 'v2.3.0' : 'unversioned');
        // Going back completely also needs the saved lock and the matching CLI.
        fs.writeFileSync(lock, original);
        installed(old, folder, names, prior.inventory);
        assert.equal(old.report(['doctor', ...target]).data.checks.lock.status, 'ok');
      }
    });
  }
});
