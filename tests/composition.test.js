'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const fixture = require('./cli-fixture');

test('doctor checks package contract without Python', t => {
  const { cwd, dest } = fixture(t);
  for (const name of ['bin', 'skills', 'profiles.json', 'package.json'])
    fs.cpSync(path.resolve(name), path.join(cwd, name), { recursive: true });
  function doctor() {
    const child = spawnSync(process.execPath, ['bin/panda-suite.js', 'doctor', '--json', '--destination', dest],
      { cwd, env: { HOME: cwd, PATH: '', PANDA_SUITE_SKIP_UPDATE_CHECK: '1' }, encoding: 'utf8' });
    assert.equal(child.status, 1, child.stderr);
    return JSON.parse(child.stdout).diagnostics[0].code;
  }
  assert.equal(doctor(), 'NO_STATE');
  function reject(file, edit, expected) {
    const target = path.join(cwd, file);
    const original = fs.readFileSync(target, 'utf8');
    try {
      const changed = edit(original);
      assert.notEqual(changed, original);
      fs.writeFileSync(target, changed);
      assert.equal(doctor(), expected, file);
    } finally { fs.writeFileSync(target, original); }
  }
  for (const value of ['[', '"true"', 'true\ntier: orchestrator', 'false', 'yes'])
    reject('skills/panda-lead/SKILL.md', s => s.replace('invocation: true', 'invocation: ' + value), 'HEADER');
  reject('skills/panda-lead/agents/openai.yaml', s => s.replace('false', 'true'), 'POLICY');
  reject('profiles.json', s => s.replace('"extends": []', '"extends": ["core"]'), 'PROFILE');
  reject('skills/panda-plan/references/planning.md', s => s + '\nInvoke panda-review', 'COMPOSITION');
  reject('bin/skill-contract.json', s => s.replace('"invoke"', '"handoff"'), 'COMPOSITION');
  reject('bin/public-catalog.json', s => s.replace('user-only', 'hybrid'), 'CATALOG');
});

test('standalone installation reports coverage and never grants invocation', t => {
  const { run, dest } = fixture(t);
  run(['install', '--skill', 'panda-plan']);
  const report = JSON.parse(run(['explain', 'panda-plan', '--json'])).data;
  assert.equal(report.tier, 'discipline');
  assert.match(report.fallback, /inline/);
  assert.match(report.authority, /Advisory/);
  assert.equal(JSON.parse(run(['doctor', '--json'])).data.contract, 'current');
  fs.appendFileSync(path.join(dest, 'panda-plan/SKILL.md'), '\nInvoke panda-lead');
  assert.equal(JSON.parse(run(['doctor', '--json'], 1)).diagnostics[0].code, 'DRIFT');
});

test('doctor checks version and independent inventory even when state matches files', t => {
  const { run, state, read, dest } = fixture(t);
  run(['install', '--skill', 'panda-lead']);
  const data = read();
  const entry = data.skills['panda-lead'];
  entry.installedVersion = '99.0.0';
  fs.writeFileSync(state, JSON.stringify(data));
  assert.equal(JSON.parse(run(['doctor', '--json'])).data.contract, 'unversioned');
  const policy = 'agents/openai.yaml';
  const bytes = 'policy:\n  allow_implicit_invocation: true\n';
  fs.writeFileSync(path.join(dest, 'panda-lead', policy), bytes);
  entry.files[policy] = require('node:crypto').createHash('sha256').update(bytes).digest('hex');
  fs.writeFileSync(state, JSON.stringify(data));
  assert.equal(JSON.parse(run(['doctor', '--json'], 1)).diagnostics[0].code, 'CONTRACT');
  assert.match(run(['doctor'], 1), /CONTRACT/);
});

test('shared release bytes keep the recorded generation and unknown bytes stay unknown', () => {
  const { generation } = require('../bin/contract-checks');
  const { hash } = require('../bin/state');
  const files = { 'SKILL.md': 'a'.repeat(64) };
  const digest = hash(JSON.stringify(Object.entries(files)));
  const row = { 'panda-plan': digest };
  const label = (legacy, installedVersion) =>
    generation({ skills: {}, legacy }, 'panda-plan', { files, installedVersion });
  const both = { 'v2.3.0': row, 'v2.2.0': row, 'pre-tier': {} };
  assert.equal(label(both, '2.3.0'), 'v2.3.0');
  assert.equal(label(both, '2.2.0'), 'v2.2.0');
  assert.equal(label(both, null), 'v2.3.0');
  // The version field alone never makes other bytes a release.
  assert.equal(label({ ...both, 'v2.3.0': {} }, '2.3.0'), 'v2.2.0');
  assert.equal(label({ 'v2.3.0': {}, 'v2.2.0': {} }, '2.3.0'), 'unknown');
});
