const fs = require('node:fs'),
  path = require('node:path');
const { execFileSync } = require('node:child_process');
const test = require('node:test'),
  assert = require('node:assert/strict');
const fixture = require('./cli-fixture');
const { checked } = require('../bin/inventory');
test('offline pack and standalone installs match original release inventory', (t) => {
  const { cwd } = fixture(t);
  const env = { ...process.env, HOME: cwd, PANDA_SUITE_SKIP_UPDATE_CHECK: '1' };
  const [pack] = JSON.parse(
    execFileSync(
      'npm',
      ['pack', '--offline', '--ignore-scripts', '--json', '--pack-destination', cwd],
      {
        env,
      },
    ),
  );
  const [preview] = JSON.parse(execFileSync('npm',
    ['pack', '--offline', '--ignore-scripts', '--json', '--dry-run'], {env}));
  assert.deepEqual(preview.files, pack.files);
  for (const {path: file} of pack.files) {
    assert.match(file, /^(bin\/|skills\/|README(?:\.th)?\.md$|plugin\.json$|\.claude-plugin\/(?:plugin|marketplace)\.json$|\.agents\/plugins\/marketplace\.json$|package\.json$|profiles\.json$|LICENSE$|SOURCE_NOTICES\.md$)/);
    assert.doesNotMatch(file, /(?:\.jsonl|\.tar|\.tgz)$|(?:^|\/)(?:captures|reviewer|validators)(?:\/|$)/);
  }
  execFileSync('tar', ['-xf', path.join(cwd, pack.filename), '-C', cwd]);
  const cli = path.join(cwd, 'package/bin/panda-suite.js');
  const index = require(path.join(cwd, 'package/bin/release-index.json'));
  for (const name of Object.keys(index.files)) {
    assert.deepEqual(fs.readFileSync(path.join(cwd, 'package', name)), fs.readFileSync(name));
  }
  assert.equal(require(path.join(cwd, 'package/bin/release.js')).health().status, 'ok');
  const policies = pack.files.filter(({path: file}) => file.endsWith('/agents/openai.yaml'))
    .filter(({path: file}) => /allow_implicit_invocation: false/.test(
      fs.readFileSync(path.join(cwd, 'package', file), 'utf8')))
    .map(({path: file}) => file.split('/')[1]).sort();
  assert.deepEqual(policies, ['panda-clean', 'panda-correct', 'panda-craft', 'panda-examine', 'panda-lead', 'panda-red', 'panda-release', 'panda-setup', 'panda-verify-bootstrap']);
  for (const [name, files] of Object.entries(require('../bin/skill-inventory.json'))) {
    const explained = JSON.parse(
      execFileSync(process.execPath, [cli, 'explain', name, '--json'], { cwd, env }),
    );
    assert.equal(explained.data.name, name);
    assert.ok(explained.data.trigger);
    assert.equal(explained.data.tier, policies.includes(name) ? 'orchestrator' : 'discipline');
    const dest = path.join(cwd, name);
    execFileSync(process.execPath, [cli, 'install', '--skill', name, '--destination', dest], {
      env,
    });
    checked(path.join(dest, name), files);
    if (name === 'panda-design') {
      const skill = path.join(dest, name);
      const example = path.join(skill, 'assets/contracts/example');
      for (const verb of ['check', 'resolve', 'evaluate']) {
        const args = [path.join(skill, 'scripts/harness.mjs'), verb,
          '--contract', path.join(example, 'contract.json')];
        if (verb === 'evaluate') args.push('--evidence', path.join(example, 'evidence.json'));
        const result = require('node:child_process').spawnSync(process.execPath, args, {cwd, env});
        assert.equal(result.status, verb === 'evaluate' ? 3 : 0, result.stdout.toString().slice(0, 300));
        if (verb === 'evaluate') assert.equal(JSON.parse(result.stdout).verdict, 'incomplete');
      }
      execFileSync(process.execPath, [cli, 'update', '--profile', 'core', '--destination', dest], {cwd, env});
      checked(skill, files);
      execFileSync(process.execPath, [cli, 'rollback', '--destination', dest], {cwd, env});
      checked(skill, files);
    }
    assert.deepEqual(
      fs.readdirSync(dest).filter((n) => !n.startsWith('.')),
      [name],
    );
  }
});
