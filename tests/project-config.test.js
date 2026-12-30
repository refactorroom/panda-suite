'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const fixture = require('./cli-fixture');
const project = require('./fixtures/roles/project.json').roles;
const user = require('./fixtures/roles/user.json').roles;
const options = ['init', '--project-config'];
const roles = ['--roles', JSON.stringify(project)];
const preview = (output) =>
  JSON.parse(
    output
      .split('\n')
      .find((s) => s.startsWith('Project config '))
      .slice(15),
  );
function setup(t) {
  const f = fixture(t);
  const home = path.join(f.cwd, 'home');
  fs.mkdirSync(home);
  const file = path.join(f.cwd, '.panda/config.json');
  const run = (args, code, env) => f.run(args, code, { HOME: home, ...env });
  const plan = (...flags) => preview(run([...options, ...flags, '--dry-run']));
  const apply = (...flags) =>
    run([...options, ...flags, '--non-interactive', '--approve-config', plan(...flags).approval]);
  return { ...f, home, file, run, plan, apply };
}

test('closed stdin requires an exact approval and plain init never creates project settings', (t) => {
  const { run, cwd, plan, dest, file } = setup(t);
  const before = fs.readdirSync(cwd);
  const first = plan();
  assert.deepEqual(first.after, { schema_version: 1, profile: 'core' });
  assert.equal(first.sources.profile, 'default');
  assert.equal(first.sources.test, 'unknown');
  assert.equal(first.before, null);
  assert.match(first.approval, /^[0-9a-f]{64}$/);
  assert.deepEqual(fs.readdirSync(cwd), before);
  for (const args of [
    options,
    [...options, '--yes'],
    [...options, '--non-interactive'],
    [...options, '--profile', 'full', '--approve-config', first.approval],
    [...options, '--approve-config', first.approval, '--dry-run'],
    ['init', '--build', 'false'],
    [...options, '--test', 'x', '--test', 'y'],
  ])
    run(args, 1);
  assert(!fs.existsSync(dest));
  run(['init', '--yes']);
  assert(!fs.existsSync(file));
});

test('local suggestions, project inputs and personal role overrides stay separate', (t) => {
  const { plan, apply, cwd, file, home, state } = setup(t);
  fs.mkdirSync(path.join(home, '.panda'));
  fs.writeFileSync(
    path.join(home, '.panda/config.json'),
    JSON.stringify({ schema_version: 1, roles: user, profile: 'full' }),
  );
  fs.writeFileSync(
    path.join(cwd, 'package.json'),
    JSON.stringify({
      packageManager: 'npm@10.8.1',
      scripts: { build: 'touch should-not-run', test: 'false' },
    }),
  );
  fs.writeFileSync(path.join(cwd, 'GLOSSARY.md'), '');
  fs.mkdirSync(path.join(cwd, 'docs/adr'), { recursive: true });
  const flags = [
    '--issue-tracker',
    'github',
    '--test',
    'node --test',
    '--verify',
    'npm run verify',
    ...roles,
  ];
  const p = plan(...flags);
  assert.deepEqual(p.after, {
    schema_version: 1,
    profile: 'core',
    issue_tracker: 'github',
    commands: { build: 'npm run build', test: 'node --test', verify: 'npm run verify' },
    glossary_path: 'GLOSSARY.md',
    adr_dir: 'docs/adr',
    roles: project,
  });
  assert.equal(p.sources.build, 'detected');
  assert.equal(p.sources.test, 'explicit');
  assert.equal(p.roleSources.review, 'user');
  assert(!JSON.stringify(p).includes('user-hint'));
  apply(...flags);
  assert.deepEqual(JSON.parse(fs.readFileSync(file)), p.after);
  const raw = fs.readFileSync(file);
  const prior = fs.readFileSync(state);
  assert.equal(plan().action, 'retain');
  apply(...flags);
  assert.deepEqual(fs.readFileSync(file), raw);
  apply('--test', 'npm test');
  assert.deepEqual(fs.readFileSync(state), prior);
  assert.equal(plan().after.commands.test, 'npm test');
  assert(!fs.existsSync(path.join(cwd, 'should-not-run')));
});

test('old approval cannot replace an edited preimage or expand the managed selection', (t) => {
  const { apply, plan, run, state, file } = setup(t);
  apply('--profile', 'architect');
  assert.equal(plan().after.profile, 'architect');
  const next = plan('--profile', 'full');
  assert.equal(next.after.profile, 'full');
  const before = fs.readFileSync(state);
  fs.appendFileSync(file, ' ');
  const edited = fs.readFileSync(file);
  run([...options, '--profile', 'full', '--approve-config', next.approval], 1);
  assert.deepEqual(fs.readFileSync(state), before);
  assert.deepEqual(fs.readFileSync(file), edited);
  apply('--profile', 'full');
  assert.equal(JSON.parse(fs.readFileSync(file)).profile, 'full');
});

test('reject ambiguous paths, symlinks and invalid roles before installing', (t) => {
  const { run, cwd, dest, home } = setup(t);
  fs.symlinkSync(home, path.join(cwd, 'link'));
  for (const flags of [
    ['--glossary-path', '../outside.md'],
    ['--glossary-path', 'link/file.md'],
    ['--adr-dir', '/tmp'],
    ['--adr-dir', '.git/adr'],
    ['--roles', 'null'],
    ['--roles', '{"review":{},"review":{"reasoning":"small"}}'],
    ['--roles', '{"bad":{"reasoning":"small"}}'],
    ['--roles', '{"review":{"reasoning":"large","model":" "}}'],
    ['--roles', '{"review":{"reasoning":"large","access":"write"}}'],
    ['--roles', '{"review":{"reasoning":"huge"}}'],
  ])
    run([...options, '--dry-run', ...flags], 1);
  fs.symlinkSync(home, path.join(cwd, '.panda'));
  run([...options, '--dry-run'], 1);
  assert(!fs.existsSync(dest));
});

test('interactive confirmation is required after the diff and agrees with explicit inputs', (t) => {
  const { run, plan, file, cwd, dest } = setup(t);
  const hook = path.join(cwd, 'prompt.cjs');
  fs.writeFileSync(
    hook,
    `
    Object.defineProperty(process.stdin,'isTTY',{value:true});
    const answers=JSON.parse(process.env.ANSWERS);
    require('node:readline/promises').createInterface=()=>({
      question: async prompt=>{ console.log('Question',prompt); return answers.shift(); },
      close:()=>require('node:assert/strict').equal(answers.length,0),
    });`,
  );
  const input = [
    'architect',
    'AGENTS.md',
    'github',
    'make build',
    'make test',
    'make verify',
    'lang/terms.md',
    'decisions',
    JSON.stringify(project),
  ];
  const answer = (last) =>
    run(options, 0, {
      NODE_OPTIONS: '--require=' + hook,
      ANSWERS: JSON.stringify([...input, last]),
    });
  const refused = answer('n');
  assert(refused.indexOf('Project config ') < refused.indexOf('Question Install'));
  assert(!fs.existsSync(dest));
  assert(!fs.existsSync(file));
  const flags = [
    '--profile',
    'architect',
    '--stub',
    'AGENTS.md',
    '--issue-tracker',
    'github',
    '--build',
    'make build',
    '--test',
    'make test',
    '--verify',
    'make verify',
    '--glossary-path',
    'lang/terms.md',
    '--adr-dir',
    'decisions',
    ...roles,
  ];
  const expected = plan(...flags);
  const accepted = preview(answer('y'));
  assert.equal(accepted.approval, expected.approval);
  assert.equal(accepted.sources.roles, 'interactive');
  assert.deepEqual(JSON.parse(fs.readFileSync(file)), expected.after);
  assert(fs.existsSync(path.join(cwd, 'AGENTS.md')));
});

test('a concurrent edit after managed success survives and project-only recovery retains backup', (t) => {
  const { run, plan, cwd, file, state, apply, read } = setup(t);
  apply();
  const flags = ['--profile', 'architect', '--test', 'make test'];
  const p = plan(...flags);
  const hook = path.join(cwd, 'race.cjs');
  const edited = '{"schema_version":1,"profile":"core","issue_tracker":"human"}\n';
  fs.writeFileSync(
    hook,
    `
    const fs=require('fs'),sync=fs.fsyncSync;
    fs.fsyncSync=function(fd) {
      sync(fd);
      if(fs.existsSync('.panda/config.json.lock')) fs.writeFileSync('.panda/config.json',${JSON.stringify(edited)});
    };`,
  );
  const error = run([...options, ...flags, '--approve-config', p.approval], 1, {
    NODE_OPTIONS: '--require=' + hook,
  });
  assert.match(error, /Managed installation complete.*Project config incomplete.*changed/);
  assert.equal(Object.keys(read().skills).length, 14);
  assert.equal(fs.readFileSync(file, 'utf8'), edited);
  assert(!fs.existsSync(file + '.lock'));
  const prior = fs.readFileSync(state);
  const archive = path.join(cwd, read().previous.path);
  const original = fs.readFileSync(archive);
  apply(...flags);
  assert.equal(JSON.parse(fs.readFileSync(file)).issue_tracker, 'human');
  assert.deepEqual(fs.readFileSync(state), prior);
  assert.deepEqual(fs.readFileSync(archive), original);
});

test('dry run with a terminal cannot prompt, execute commands, call the network or write', (t) => {
  const { run, cwd } = setup(t);
  const hook = path.join(cwd, 'deny.cjs');
  fs.writeFileSync(
    hook,
    `
    Object.defineProperty(process.stdin,'isTTY',{value:true});
    const deny=()=>process.exit(90);
    require('node:readline/promises').createInterface=deny;
    for(const k of ['writeFileSync','mkdirSync','copyFileSync','renameSync','unlinkSync','linkSync']) require('fs')[k]=deny;
    for(const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync']) require('child_process')[k]=deny;
    global.fetch=deny;
    require('net').Socket.prototype.connect=deny;`,
  );
  const out = run(
    [...options, '--build', 'touch injected', '--stub', 'AGENTS.md', '--dry-run'],
    0,
    { NODE_OPTIONS: '--require=' + hook },
  );
  assert.equal(preview(out).after.commands.build, 'touch injected');
  assert.deepEqual(fs.readdirSync(cwd).sort(), ['deny.cjs', 'home']);
});

test('new config publication is exclusive and lock ownership survives refusal', (t) => {
  const { cwd, run, file, plan, read } = setup(t);
  const old = plan();
  const hook = path.join(cwd, 'concurrent.cjs');
  fs.writeFileSync(
    hook,
    `
    const fs=require('fs'),link=fs.linkSync;
    fs.linkSync=(src,dst)=>{if(dst.endsWith('/.panda/config.json'))fs.writeFileSync(dst,'human');
      return link(src,dst);};`,
  );
  assert.match(
    run([...options, '--approve-config', old.approval], 1, { NODE_OPTIONS: '--require=' + hook }),
    /Managed installation complete/,
  );
  assert.equal(fs.readFileSync(file, 'utf8'), 'human');
  assert.equal(Object.keys(read().skills).length, 8);
  fs.writeFileSync(file, '{"schema_version":1,"profile":"core"}');
  const flags = ['--test', 'node --test'];
  const next = plan(...flags);
  fs.writeFileSync(file + '.lock', 'another writer');
  run([...options, ...flags, '--approve-config', next.approval], 1);
  assert.equal(fs.readFileSync(file + '.lock', 'utf8'), 'another writer');
  assert.equal(fs.readFileSync(file, 'utf8'), '{"schema_version":1,"profile":"core"}');
});

test('redact token-like settings in previews and preserve untouched custom formatting', (t) => {
  const { file, cwd, apply, plan } = setup(t);
  const raw = '{"profile":"core","commands":{},"schema_version":1}\n';
  fs.mkdirSync(path.join(cwd, '.panda'));
  fs.writeFileSync(file, raw);
  apply();
  assert.equal(fs.readFileSync(file, 'utf8'), raw);
  const p = plan('--test', 'runner --token=fixture-only');
  assert.equal(p.after.commands.test, '[redacted]');
});

test('custom destination identifies the same project from another working directory', (t) => {
  const { apply, cwd, dest, home, file } = setup(t);
  apply();
  fs.writeFileSync(file, '{"schema_version":1,"profile":"full"}');
  fs.mkdirSync(path.join(home, '.panda'));
  fs.writeFileSync(path.join(home, '.panda/config.json'), JSON.stringify({ roles: user }));
  const cli = require.resolve('../bin/panda-suite.js');
  for (const from of [home, path.dirname(cwd), cwd]) {
    const result = require('node:child_process').spawnSync(
      process.execPath,
      [cli, 'doctor', '--destination', dest, '--json'],
      { cwd: from, env: { ...process.env, HOME: home } },
    );
    assert.equal(JSON.parse(result.stdout).data.checks.config.status, 'mismatch');
    assert.equal(result.status, 1);
  }
  const { projectRoot } = require('../bin/project-config');
  assert.equal(projectRoot(path.join(require('node:os').homedir(), 'dest')), null);
});

test('preview rejects overlapping file and directory effects before installation', (t) => {
  const { cwd, run, dest } = setup(t);
  const pinned = fixture(t, fixture.pinned(t));
  const home = { HOME: path.join(pinned.cwd, 'home') };
  const write = ['install', '--profile', 'core', '--write-lock'];
  const config = path.join(pinned.cwd, '.panda/config.json');
  const { tree } = require('../bin/inventory');
  fs.mkdirSync(path.dirname(config));
  const collision = JSON.stringify({schema_version: 1, profile: 'core', adr_dir: '.panda/skills-lock.json/adr'});
  fs.writeFileSync(config, collision);
  const early = tree(pinned.cwd);
  pinned.run([...write, '--dry-run'], 1, home);
  pinned.run(write, 1, home);
  assert.deepEqual(tree(pinned.cwd), early);
  fs.unlinkSync(config);
  const race = path.join(pinned.cwd, 'late.cjs');
  fs.writeFileSync(race, [
    "const fs=require('fs'), sync=fs.fsyncSync;",
    "fs.fsyncSync=fd=>{sync(fd); if(fs.existsSync('.panda/skills-lock.json.lock'))",
    "fs.writeFileSync('.panda/config.json'," + JSON.stringify(collision) + ");};",
  ].join('\n'));
  assert.match(pinned.run(write, 1, {...home, NODE_OPTIONS: '--require=' + race}), /Project lock incomplete/);
  assert.equal(fs.readFileSync(config, 'utf8'), collision);
  assert.deepEqual(fs.readdirSync(path.dirname(config)), ['config.json']);
  fs.unlinkSync(config);
  pinned.run(write, 0, home);
  const adr = '.panda/skills-lock.json.notes';
  const safe = [...options, '--adr-dir', adr];
  const { approval } = preview(pinned.run([...safe, '--dry-run'], 0, home));
  pinned.run([...safe, '--approve-config', approval], 0, home);
  fs.mkdirSync(path.join(pinned.cwd, adr));
  fs.writeFileSync(path.join(pinned.cwd, adr, 'one.md'), 'decision');
  const original = tree(pinned.cwd);
  for (const mode of [['--dry-run'], ['--approve-config', approval]]) {
    pinned.run([...options, '--adr-dir', '.panda/skills-lock.json.lock', ...mode], 1, home);
    assert.deepEqual(tree(pinned.cwd), original);
  }
  const before = fs.readdirSync(cwd);
  for (const flags of [
    ['--stub', 'AGENTS.md', '--adr-dir', 'AGENTS.md/decisions'],
    ['--glossary-path', 'dest/readme.md'],
    ['--adr-dir', 'dest'],
    ['--adr-dir', '.panda'],
    ...['.panda/skills-lock.json', '.Panda/SKILLS-lock.json.lock'].flatMap((name) => [
      ['--adr-dir', name],
      ['--adr-dir', name + '/decisions'],
      ['--glossary-path', name + '/terms.md'],
    ]),
    ['--glossary-path', 'doc.md', '--adr-dir', 'doc.md'],
    ['--glossary-path', '.panda/config.json/doc.md'],
    ['--stub', 'AGENTS.md', '--glossary-path', 'AGENTS.md'],
  ])
    run([...options, '--dry-run', ...flags], 1);
  for (const args of [
    ['AGENTS.md', '--stub', 'AGENTS.md'],
    ['foo.md', '--glossary-path', 'foo.md'],
  ]) {
    const result = require('node:child_process').spawnSync(
      process.execPath,
      [require.resolve('../bin/panda-suite.js'), ...options, '--dry-run', '--destination', ...args],
      { cwd, env: { ...process.env, HOME: path.join(cwd, 'home') } },
    );
    assert.equal(result.status, 1);
  }
  assert.deepEqual(fs.readdirSync(cwd), before);
  assert(!fs.existsSync(dest));
});

test('suggest only present scripts with one supported root manager', (t) => {
  const { cwd, plan, run, apply } = setup(t);
  const manifest = path.join(cwd, 'package.json');
  const scripts = { test: 'touch injected', build: 'false', verify: 'false' };
  for (const [packageManager, locks, expected, reason] of [
    [undefined, ['package-lock.json'], 'npm'],
    [undefined, ['pnpm-lock.yaml'], 'pnpm'],
    [undefined, ['yarn.lock'], 'yarn'],
    [undefined, ['bun.lock'], 'bun'],
    [undefined, ['bun.lockb'], 'bun'],
    [undefined, ['bun.lock', 'bun.lockb'], 'bun'],
    ['pnpm@9.1.0', [], 'pnpm'],
    ['yarn@4.0.0-rc.2+sha512.001', ['yarn.lock'], 'yarn'],
    ['bun@1.2.3+ci-12', [], 'bun'],
    [undefined, [], null, 'no_manager'],
    [undefined, ['bun.lock', 'yarn.lock'], null, 'conflict'],
    ['yarn@4.2.1', ['package-lock.json'], null, 'conflict'],
    ...['pnpm@', 'pnpm@1.0', 'pnpm@01.0.0', 'pnpm@1.0.0-01', 'pnpm@1.0.0+',
      'pnpm@1.0.0-rc..1', 'deno@2.0.0', null, '', 4, ['npm@1.2.3']].map(
      (bad) => [bad, ['package-lock.json'], null, 'invalid_declaration'],
    ),
  ]) {
    fs.writeFileSync(manifest, JSON.stringify({ packageManager, scripts }));
    for (const name of locks) fs.writeFileSync(path.join(cwd, name), '');
    const p = plan();
    assert.equal(p.manager_reason, reason);
    for (const name of Object.keys(scripts)) {
      assert.equal(p.sources[name], expected ? 'detected' : 'unknown');
      assert.equal(p.after.commands?.[name], expected ? expected + ' run ' + name : undefined);
    }
    assert.equal(p.after.manager_reason, undefined);
    for (const name of locks) fs.unlinkSync(path.join(cwd, name));
  }
  fs.writeFileSync(manifest, JSON.stringify({ packageManager: 'npm@1.0.0', scripts: { test: scripts.test } }));
  const before = require('../bin/inventory').tree(cwd);
  assert.deepEqual(plan().after.commands, { test: 'npm run test' });
  run(['doctor', '--json'], 1);
  assert.deepEqual(require('../bin/inventory').tree(cwd), before);
  apply();
  const installed = require('../bin/inventory').tree(cwd);
  run(['doctor', '--json']);
  assert.deepEqual(require('../bin/inventory').tree(cwd), installed);
  assert(!fs.existsSync(path.join(cwd, 'injected')));
});

test('incidental files, linked locks and linked manifests cannot choose a manager', (t) => {
  const { cwd, plan } = setup(t);
  for (const dir of ['examples', 'node_modules/lib']) {
    const folder = path.join(cwd, dir);
    fs.mkdirSync(folder, { recursive: true });
    fs.writeFileSync(path.join(folder, 'pnpm-lock.yaml'), '');
    fs.writeFileSync(path.join(folder, 'package.json'),
      JSON.stringify({ packageManager: 'pnpm@9.1.0', scripts: { test: 'false' } }));
  }
  const pkg = path.join(cwd, 'package.json');
  fs.writeFileSync(pkg, JSON.stringify({ scripts: { test: 'false' } }));
  fs.symlinkSync('examples/pnpm-lock.yaml', path.join(cwd, 'pnpm-lock.yaml'));
  fs.linkSync(path.join(cwd, 'examples/pnpm-lock.yaml'), path.join(cwd, 'yarn.lock'));
  assert.equal(plan().manager_reason, 'no_manager');
  assert.equal(plan().after.commands, undefined);
  fs.unlinkSync(pkg);
  fs.symlinkSync('examples/package.json', pkg);
  assert.equal(plan().after.commands, undefined);
});

test('manager conflict preserves explicit, terminal and saved values', (t) => {
  const { cwd, apply, file, run, plan } = setup(t);
  apply('--test', 'npm run test');
  const saved = fs.readFileSync(file);
  fs.writeFileSync(path.join(cwd, 'package.json'), JSON.stringify({
    packageManager: 'pnpm@9.1.0',
    scripts: { build: 'false', test: 'touch injected', verify: 'false' },
  }));
  const retained = plan();
  assert.equal(retained.sources.test, 'existing');
  assert.deepEqual(retained.command_conflicts, { test: { saved: 'npm', detected: 'pnpm' } });
  assert.deepEqual(retained.after.commands,
    { build: 'pnpm run build', test: 'npm run test', verify: 'pnpm run verify' });
  assert.equal(retained.after.command_conflicts, undefined);
  assert.equal(plan('--test', 'pnpm run test').command_conflicts, undefined);
  assert.deepEqual(fs.readFileSync(file), saved);
  assert(!fs.existsSync(path.join(cwd, 'injected')));
  fs.writeFileSync(path.join(cwd, 'yarn.lock'), '');
  const hook = path.join(cwd, 'decline.cjs');
  fs.writeFileSync(hook, `
    Object.defineProperty(process.stdin, 'isTTY', {value: true});
    require('node:readline/promises').createInterface = () => ({
      question: async q => q.startsWith('verify ') ? 'make verify' : '',
      close() {},
    });`);
  const { tree } = require('../bin/inventory');
  const before = tree(cwd);
  const p = preview(run([...options, '--build', 'make'], 0, { NODE_OPTIONS: '--require=' + hook }));
  assert.equal(p.manager_reason, 'conflict');
  assert.deepEqual(p.after.commands, { build: 'make', test: 'npm run test', verify: 'make verify' });
  assert.deepEqual([p.sources.build, p.sources.test, p.sources.verify], ['explicit', 'existing', 'interactive']);
  assert.deepEqual(fs.readFileSync(file), saved);
  assert.deepEqual(tree(cwd), before);
});

test('manager and script drift invalidates approval before install and publication', (t) => {
  const { cwd, dest, file, run, plan, read } = setup(t);
  const manifest = path.join(cwd, 'package.json');
  const manifestText = (test) => JSON.stringify({ scripts: { test } });
  fs.writeFileSync(manifest, manifestText('false'));
  fs.writeFileSync(path.join(cwd, 'pnpm-lock.yaml'), '');
  const old = plan();
  fs.writeFileSync(manifest, manifestText('touch injected'));
  assert.notEqual(plan().approval, old.approval);
  run([...options, '--approve-config', old.approval], 1);
  assert(!fs.existsSync(dest));

  const hook = path.join(cwd, 'race.cjs');
  fs.writeFileSync(hook, `
    const fs = require('node:fs'), log = console.log, sync = fs.fsyncSync;
    console.log = (...args) => {
      log(...args);
      if (process.env.EARLY && args[0].startsWith('Project config '))
        fs.renameSync('pnpm-lock.yaml', 'yarn.lock');
    };
    fs.fsyncSync = fd => {
      sync(fd);
      if (fs.existsSync('.panda/config.json.lock'))
        fs.writeFileSync('package.json', ${JSON.stringify(manifestText('user edit'))});
    };
  `);
  const race = (extra) => run([...options, '--approve-config', plan().approval], 1,
    { NODE_OPTIONS: '--require=' + hook, ...extra });
  assert.match(race({ EARLY: '1' }), /changed.*Preview again/);
  assert(!fs.existsSync(dest));
  assert.match(race(), /Managed installation complete.*Project config incomplete.*changed/);
  assert.equal(Object.keys(read().skills).length, 8);
  assert.equal(fs.readFileSync(manifest, 'utf8'), manifestText('user edit'));
  assert(!fs.existsSync(file) && !fs.existsSync(file + '.lock'));
  assert(!fs.existsSync(path.join(cwd, 'injected')));
});
