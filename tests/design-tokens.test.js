const { fixture, root } = require('./fixtures/design/contract/cli');
const assert = require('node:assert/strict');
require('node:test')('language coverage, theme and alias safety', (t) => {
  const { read, write, run } = fixture(t),
    c = read('contract.json'),
    s = read('tokens.json');
  assert.deepEqual(
    require(root + '/assets/contracts/design.schema.json').properties.design
      .properties.language.enum,
    require('./fixtures/design/tokens/languages.json'),
  );
  for (const id of require('./fixtures/design/tokens/languages.json'))
    assert.ok(
      require('node:fs').existsSync(
        root + '/references/languages/' + id + '.md',
      ),
    );
  const a = run('resolve').scenarios;
  assert.equal(a.length, 12);
  assert.equal(a[0].roles['table.focus'].value, '#1d4ed8');
  assert.equal(a[1].roles.feedback.value, '0ms');
  assert.equal(a[2].roles.body.origin, 'min:768');
  assert.equal(a[6].roles.destructive.origin, 'dark');
  s.base.reverse();
  write('tokens.json', s);
  assert.deepEqual(run('resolve').scenarios, a);
  c.design.theme = 'high-contrast';
  for (const [density, value] of Object.entries({
    compact: '8px',
    comfortable: '12px',
    spacious: '20px',
  })) {
    c.product.density = density;
    write('contract.json', c);
    const roles = run('resolve').scenarios[0].roles;
    assert.equal(roles.gap.value, value);
    assert.equal(roles.focus.value, 'CanvasText');
  }
  for (const change of [
    { ref: 'missing' },
    { ref: 'table.focus' },
    { type: 'duration' },
    { value: 'red' },
  ]) {
    const b = structuredClone(s);
    Object.assign(
      b.base.find((t) => t.id === 'table.focus'),
      change,
    );
    write('tokens.json', b);
    run('resolve', 2);
  }
});
