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
    full: 31,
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
