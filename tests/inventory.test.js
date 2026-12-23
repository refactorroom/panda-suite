const test = require('node:test'),
  assert = require('node:assert/strict');
const { checked, tree } = require('../bin/inventory');
test('inventory covers all files, including upstream omissions', () => {
  const expected = require('../bin/skill-inventory.json');
  for (const [n, files] of Object.entries(expected)) checked('skills/' + n, files);
  const actual = tree('skills/panda-plan');
  const altered = { ...actual, 'SKILL.md': '0'.repeat(64) };
  for (const files of [altered, {}, { ...actual, extra: 'x' }])
    assert.throws(() => checked('skills/panda-plan', files));
});
