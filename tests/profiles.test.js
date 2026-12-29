'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const registry = require('../profiles.json');
const { resolveProfile, select } = require('../bin/profiles');
const available = require('node:fs')
  .readdirSync('skills')
  .filter((n) => !n.startsWith('.'));

test('profile inheritance and additive updates', () => {
  for (const [name, count] of Object.entries({
    core: 8,
    architect: 14,
    security: 5,
    'docs-brand': 4,
    full: 35,
  })) {
    assert.equal(resolveProfile(registry, name, available).length, count);
  }
  const r = structuredClone(registry);
  r.profiles.core.extends.push('full');
  assert.throws(() => resolveProfile(r, 'core', available));
  const result = select({ command: 'update', profile: 'core' }, available, {
    skills: { 'panda-plan': {}, 'panda-logo': {} },
  });
  assert.deepEqual(result.retain, ['panda-logo']);
  assert.equal(result.add.length, 7);
  assert.deepEqual(result.replace, ['panda-plan']);
});

test('selected profile receives only its own opt-in policies', (t) => {
  const fs = require('node:fs');
  const path = require('node:path');
  const { run, dest } = require('./cli-fixture')(t);
  run(['install', '--profile', 'core']);
  const selected = resolveProfile(registry, 'core', available);
  assert.deepEqual(fs.readdirSync(dest).filter(n => !n.startsWith('.')).sort(), selected);
  for (const name of available) {
    if (require('../bin/public-catalog.json')[name].mode !== 'user-only') continue;
    assert.equal(fs.existsSync(path.join(dest, name, 'agents/openai.yaml')), selected.includes(name));
  }
});
