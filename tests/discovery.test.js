'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync, spawnSync } = require('node:child_process');
const fixture = require('./cli-fixture');

function packed(t, home = '') {
  const { cwd, dest, state } = fixture(t);
  const env = { ...process.env, HOME: path.join(cwd, home) };
  const [pack] = JSON.parse(
    execFileSync(
      'npm',
      ['pack', '--offline', '--ignore-scripts', '--json', '--pack-destination', cwd],
      { env },
    ),
  );
  execFileSync('tar', ['-xf', path.join(cwd, pack.filename), '-C', cwd]);
  const bin = path.join(cwd, 'package/bin');
  const guard = path.join(cwd, 'guard.cjs');
  fs.writeFileSync(
    guard,
    `
    const deny = () => process.exit(90);
    for (const k of ['writeFileSync','appendFileSync','mkdirSync','copyFileSync','renameSync','unlinkSync','linkSync','createWriteStream'])
      require('fs')[k] = deny;
    for (const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])
      require('child_process')[k] = deny;
    global.fetch = require('net').Socket.prototype.connect = deny;
    require('readline').createInterface = require('readline/promises').createInterface = deny;
  `,
  );
  function run(args, code = 0) {
    const readonly = ['doctor', 'suggest', 'explain'].includes(args[0]);
    const result = spawnSync(
      process.execPath,
      [
        ...(readonly ? ['--require', guard] : []),
        path.join(bin, 'panda-suite.js'),
        ...args,
        '--destination',
        dest,
      ],
      { cwd, env, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] },
    );
    assert.equal(result.status, code, result.stderr + result.stdout);
    return result.stdout;
  }
  function both(args, code) {
    const json = JSON.parse(run([...args, '--json'], code));
    const text = run(args, code);
    assert.equal(json.schema_version, 1);
    assert.equal(json.command, args[0]);
    assert.equal(json.status, ['ok', 'invalid', 'unavailable'][code ?? 0]);
    for (const d of json.diagnostics) assert.ok(text.includes(d.code));
    const { gates, candidates, remedy, notice } = json.data;
    if (gates) {
      assert.ok(text.includes(notice));
      if (remedy) assert.ok(text.includes(remedy));
      for (const g of gates) {
        assert.ok(text.includes(g.title + (g.blocked ? ' [blocked]' : '') + ':'));
        for (const c of g.conditional) assert.ok(text.includes(c.status + ' · ' + c.trigger));
        for (const item of [...g.required, ...g.conditional.flatMap((c) => c.anyOf)])
          assert.ok(text.includes(item.name + ' (' + item.health + ')'));
      }
    }
    if (candidates) {
      if (!candidates.length) assert.match(text, /No match/);
      for (const c of candidates) {
        for (const value of Object.values(c)) assert.ok(text.includes(value));
        assert.equal(c.example, '$' + c.name + ' <task>');
      }
    }
    return json.data;
  }
  return { bin, dest, state, run, both };
}

test('packed ADLC checks actual members through additions, drift and repair', (t) => {
  const { bin, dest, state, run, both } = packed(t);
  const check = (code) => both(['doctor', '--adlc'], code);
  const missing = (data) =>
    data.gates
      .flatMap((g) => g.required)
      .filter((x) => x.health === 'missing')
      .map((x) => x.name);
  assert.equal(check(1).gates[0].required[0].health, 'unknown');
  assert(!fs.existsSync(dest));
  run(['install', '--profile', 'core']);
  const saved = fs.readFileSync(state);
  const core = check(1);
  assert.deepEqual(missing(core), [
    'panda-brainstorm',
    'panda-impact',
    'panda-spec',
    'panda-craft',
    'panda-release',
  ]);
  assert.match(core.remedy, /--profile full .*--dry-run/);
  assert.deepEqual(fs.readFileSync(state), saved);
  assert.match(run(['doctor']), /Clean managed state/);
  assert.equal(JSON.parse(run(['explain', 'panda-lead', '--json'])).data.mode, 'user-only');
  run(['install', '--profile', 'architect']);
  assert.deepEqual(missing(check(1)), ['panda-craft', 'panda-release']);
  run(['install', '--skill', 'panda-craft']);
  assert.deepEqual(missing(check(1)), ['panda-release']);
  run(['install', '--skill', 'panda-release']);
  const mixed = check(0);
  assert.deepEqual(
    mixed.gates[4].conditional[2].anyOf.map((x) => x.health),
    ['missing', 'missing', 'missing'],
  );
  const ui = (data) =>
    data.gates[4].conditional
      .filter((c) => c.trigger.startsWith('User-visible changes'))
      .map((c) => [c.status, c.anyOf[0].name, c.anyOf[0].health]);
  for (const partial of [core, mixed]) {
    assert.deepEqual(ui(partial), [
      ['pending', 'panda-design', 'missing'],
      ['pending', 'panda-test', 'healthy'],
    ]);
  }
  run(['install', '--profile', 'full']);
  const full = check(0);
  assert.match(full.notice, /No approval/);
  assert.deepEqual(
    full.gates.map((g) => g.required.map((x) => x.name)),
    [
      ['panda-lead'],
      ['panda-brainstorm', 'panda-requirements', 'panda-impact', 'panda-spec'],
      ['panda-plan', 'panda-git'],
      ['panda-test', 'panda-execute'],
      ['panda-craft', 'panda-review'],
      ['panda-release'],
      ['panda-git', 'panda-lead'],
    ],
  );
  assert.ok(full.gates.every((g) => !g.blocked));
  const conditions = full.gates.flatMap((g) => g.conditional);
  assert.deepEqual(
    conditions.map((c) => c.anyOf.map((i) => i.name)),
    [
      ['panda-security'],
      ['panda-perf'],
      ['panda-skill-lab', 'panda-invaris', 'panda-evaris'],
      ['panda-design'],
      ['panda-test'],
      ['panda-write'],
      ['panda-manual'],
    ],
  );
  assert.ok(conditions.every((c) => c.status === 'pending'));
  const source = (owner) =>
    fs.readFileSync(path.join(bin, '../skills', 'panda-' + owner, 'references/adlc.md'), 'utf8');
  const workflow = source('lead').split('## Full workflow')[1] + source('craft');
  const documented = new Set(workflow.match(/panda-[a-z-]+/g));
  const reported = new Set(
    full.gates
      .flatMap((g) => [...g.required, ...g.conditional.flatMap((c) => c.anyOf)])
      .map((item) => item.name),
  );
  documented.add('panda-lead');
  assert.deepEqual(reported, documented);
  assert.deepEqual(ui(full), [
    ['pending', 'panda-design', 'healthy'],
    ['pending', 'panda-test', 'healthy'],
  ]);
  const form = path.join(dest, 'panda-design/references/components/form.md');
  const original = fs.readFileSync(form);
  fs.unlinkSync(form);
  assert.notEqual(ui(check(1))[0][2], 'healthy');
  fs.writeFileSync(form, original);
  assert.deepEqual(ui(check(0)), ui(full));
  const file = path.join(dest, 'panda-craft/references/adlc.md');
  const bytes = fs.readFileSync(file);
  fs.unlinkSync(file);
  const damaged = check(1);
  assert.deepEqual(
    damaged.gates.filter((g) => g.blocked).map((g) => g.phase),
    [4],
  );
  assert.equal(damaged.gates[4].required[0].health, 'unhealthy');
  fs.writeFileSync(file, bytes);
  assert.deepEqual(check(0), full);
  fs.writeFileSync(state, '{');
  assert.equal(check(1).gates[0].required[0].health, 'unknown');
});

test('packed bilingual suggestions are advisory, ordered and bound to reviewed inputs', (t) => {
  const { bin, dest, run, both } = packed(t);
  const suggest = (goal) => both(['suggest', goal]).candidates;
  assert.equal(suggest('debug a crash')[0].health, 'unknown');
  assert(!fs.existsSync(dest));
  run(['install', '--profile', 'core']);
  for (const [goal, name] of [
    ['why does it crash?', 'panda-debugger'],
    ['ช่วยหาสาเหตุบั๊ก', 'panda-debugger'],
    ['Review this diff', 'panda-review'],
    ['ช่วยตรวจโค้ดให้หน่อย', 'panda-review'],
  ]) {
    const [c] = suggest(goal);
    assert.equal(c.name, name);
    assert.equal(c.health, 'healthy');
    assert.equal(c.mode, require('../bin/public-catalog.json')[name].mode);
    assert.ok(c.reason);
  }
  const tie = suggest('review and debug');
  assert.deepEqual(
    tie.map((c) => c.name),
    ['panda-debugger', 'panda-review'],
  );
  assert.deepEqual(suggest('debug and review'), tie);
  assert.deepEqual(suggest('preview a sunset'), []);
  for (const goal of ['coordinate a review', 'ประสานงานตรวจโค้ด']) {
    const choices = suggest(goal);
    assert.deepEqual(
      choices.map((c) => c.name),
      ['panda-lead'],
    );
    assert.equal(choices[0].mode, 'user-only');
  }
  for (const goal of ['prevent a recurring mistake', 'ป้องกันการทำผิดซ้ำ']) {
    const [candidate] = suggest(goal);
    assert.equal(candidate.name, 'panda-correct');
    assert.equal(candidate.mode, 'user-only');
    assert.equal(candidate.health, 'missing');
    assert.equal(candidate.example, '$panda-correct <task>');
    assert.match(candidate.remedy, /install --skill panda-correct .*--dry-run/);
  }
  assert.deepEqual(suggest('review a repeated mistake').map((c) => c.name),
    ['panda-correct', 'panda-review']);
  assert.deepEqual(suggest('coordinate prevention of a repeated mistake').map((c) => c.name),
    ['panda-lead']);
  run(['install', '--skill', 'panda-correct']);
  assert.equal(suggest('prevent recurrence')[0].health, 'healthy');
  const helper = path.join(dest, 'panda-correct/scripts/guard.py');
  const original = fs.readFileSync(helper);
  fs.appendFileSync(helper, ' ');
  assert.equal(both(['suggest', 'prevent recurrence'], 1).candidates[0].health, 'unhealthy');
  fs.writeFileSync(helper, original);
  assert.equal(suggest('prevent recurrence')[0].health, 'healthy');
  for (const goal of ['generate a verifier', 'สร้างตัวตรวจสอบโครงการ']) {
    const [candidate] = suggest(goal);
    assert.equal(candidate.name, 'panda-verify-bootstrap');
    assert.equal(candidate.mode, 'user-only');
    assert.equal(candidate.health, 'missing');
    assert.match(candidate.remedy, /install --skill panda-verify-bootstrap .*--dry-run/);
  }
  run(['install', '--skill', 'panda-verify-bootstrap']);
  assert.equal(suggest('local verifier')[0].health, 'healthy');
  const [missing] = suggest('performance');
  assert.equal(missing.health, 'missing');
  assert.match(missing.remedy, /install --skill panda-perf .*--dry-run/);
  assert.doesNotMatch(run(['suggest', 'review NEVER_RELAY_THIS']), /NEVER_RELAY_THIS/);
  fs.unlinkSync(path.join(dest, 'panda-review/SKILL.md'));
  assert.equal(both(['suggest', 'review'], 1).candidates[0].health, 'unhealthy');
  const index = path.join(bin, 'capabilities.json');
  fs.appendFileSync(index, ' ');
  assert.match(run(['suggest', 'review'], 1), /CAPABILITIES/);
  fs.writeFileSync(path.join(bin, 'skill-inventory.json'), '{}');
  assert.match(run(['doctor', '--adlc'], 1), /CATALOG/);
  assert.match(run(['suggest', 'review'], 1), /CATALOG/);
});

test('legacy members need a selection-preserving update before adding missing skills', (t) => {
  const { lifecycle } = require('../bin/discovery');
  const managed = Object.keys(require('../bin/public-catalog.json'));
  const generations = Object.fromEntries(managed.map((n) => [n, 'current']));
  generations['panda-lead'] = 'pre-tier';
  const result = lifecycle(
    { data: { managed, generations }, diagnostics: [], status: 'ok' },
    '/skills',
  );
  assert.match(result.data.remedy, /panda-suite update --destination .*--dry-run/);
  assert.doesNotMatch(result.data.remedy, /install --profile/);
  if (!process.env.PANDA_BASE_TGZ) {
    t.diagnostic('Set PANDA_BASE_TGZ for the packed mixed v2.2.0 rehearsal.');
    return;
  }
  const { bin, dest, run, both } = packed(t);
  const archive = fs.readFileSync(process.env.PANDA_BASE_TGZ);
  assert.equal(
    require('node:crypto').createHash('sha256').update(archive).digest('hex'),
    '863e2e67f1bb6a80baaac5203bbb495b2acde0a1ea8f80164fd4b5996b332af2',
  );
  const old = path.join(bin, '../../released');
  fs.mkdirSync(old);
  execFileSync('tar', ['-xzf', '-', '-C', old], { input: archive });
  execFileSync(
    process.execPath,
    [
      path.join(old, 'package/bin/panda-suite.js'),
      'install',
      '--skill',
      'panda-lead',
      '--destination',
      dest,
    ],
    { cwd: old },
  );
  run(['install', '--profile', 'core']);
  const check = (code) => both(['doctor', '--adlc'], code);
  const core = check(1);
  assert.match(core.remedy, /panda-suite update/);
  assert.match(core.remedy, /install --profile full/);
  run(['install', '--profile', 'full']);
  const full = check(1);
  assert.equal(full.gates[0].required[0].health, 'unhealthy');
  assert.match(full.remedy, /panda-suite update --destination .*--dry-run/);
  assert.doesNotMatch(full.remedy, /install --profile/);
  assert.match(both(['suggest', 'coordinate']).candidates[0].remedy, /panda-suite update/);
  const preview = JSON.parse(run(['update', '--dry-run']));
  assert.deepEqual(preview.add, []);
  assert.deepEqual(preview.replace, ['panda-lead']);
  run(['update']);
  assert.ok(check(0).gates.every((g) => !g.blocked));
});

test('complete lifecycle membership never hides another fault or changes a file', (t) => {
  const { bin, dest, state, run, both } = packed(t, 'home'); // A project install, not a global one.
  const root = path.dirname(dest);
  const { tree } = require('../bin/inventory');
  const codes = (code) =>
    JSON.parse(run(['doctor', '--adlc', '--json'], code)).diagnostics.map((d) => d.code);
  // The smallest custom selection that covers every mandatory phase.
  const required = ['lead', 'brainstorm', 'requirements', 'impact', 'spec', 'plan', 'git', 'test',
    'execute', 'craft', 'review', 'release'];
  run(['install', ...required.flatMap((id) => ['--skill', 'panda-' + id])]);
  const complete = both(['doctor', '--adlc'], 0);
  assert.ok(complete.gates.every((g) => !g.blocked));
  assert.ok(complete.gates.flatMap((g) => g.conditional).every((c) => c.status === 'pending'));
  assert.equal(complete.notice, 'Membership only. No approval granted.');
  assert.doesNotMatch(JSON.stringify(complete), /reviewer|activated|host/i);

  function fault(expected, blocked, apply, exit = 1) {
    const undo = apply();
    const before = tree(root);
    const { gates } = both(['doctor', '--adlc'], exit);
    assert.deepEqual(codes(exit), expected);
    assert.equal(gates.some((g) => g.blocked), blocked, expected.join());
    assert.deepEqual(tree(root), before);
    undo();
    assert.deepEqual(both(['doctor', '--adlc'], 0), complete);
  }
  function edit(file, body) {
    return () => {
      const old = fs.existsSync(file) ? fs.readFileSync(file) : null;
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file, body(old));
      return () => (old ? fs.writeFileSync(file, old) : fs.unlinkSync(file));
    };
  }
  const config = (extra) => edit(path.join(root, '.panda/config.json'),
    () => JSON.stringify({ schema_version: 1, profile: 'core', ...extra }));
  fault(['PROJECT_CONFIG'], false, config({ other: true }));
  // This selection lacks Debugger, so a core config is a mismatch too. Both stay visible.
  fault(['PROJECT_CONFIG', 'VERIFIER_MISSING'], false, config({ commands: { verify: '$verify-ledger' } }));
  // An untagged package cannot check any lock, so this one is unavailable. A tagged one finds it invalid.
  const tagged = require('../bin/release-index.json').commit;
  fault(['PROJECT_LOCK'], false, edit(path.join(root, '.panda/skills-lock.json'), () => '{}'), tagged ? 1 : 2);
  fault(['RELEASE'], false, edit(path.join(bin, '../plugin.json'), (old) => old + ' '));
  fault(['ADLC_BLOCKED', 'DRIFT'], true,
    edit(path.join(dest, 'panda-spec/SKILL.md'), (old) => old + 'local edit'));
  fault(['ADLC_BLOCKED', 'INTERRUPTED'], true, () => {
    const journal = path.join(dest, '.panda-suite-transaction');
    fs.mkdirSync(journal);
    return () => fs.rmdirSync(journal);
  });
  // Unknown bytes that agree with their own state record are still unknown.
  fault(['ADLC_BLOCKED', 'CONTRACT'], true, () => {
    const file = path.join(dest, 'panda-spec/SKILL.md');
    const old = [fs.readFileSync(file), fs.readFileSync(state)];
    fs.appendFileSync(file, 'repackaged');
    const data = JSON.parse(old[1]);
    data.skills['panda-spec'].files['SKILL.md'] = require('../bin/state').hash(fs.readFileSync(file));
    fs.writeFileSync(state, JSON.stringify(data));
    return () => { fs.writeFileSync(file, old[0]); fs.writeFileSync(state, old[1]); };
  });

  // A blocked lifecycle leaves standalone work available.
  fs.rmSync(dest, { recursive: true });
  run(['install', '--profile', 'core']);
  const saved = tree(root);
  assert.deepEqual(both(['doctor', '--adlc'], 1).gates.filter((g) => g.blocked).map((g) => g.phase), [1, 4, 5]);
  assert.equal(both(['suggest', 'review the diff'], 0).candidates[0].health, 'healthy');
  assert.match(run(['doctor']), /Clean managed state/);
  assert.deepEqual(tree(root), saved);
});
