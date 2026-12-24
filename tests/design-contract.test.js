const { fixture } = require('./fixtures/design/contract/cli');
const test = require('node:test'),
  assert = require('node:assert/strict'),
  fs = require('node:fs');
test('linked files, defaults and rejection boundaries', (t) => {
  const { run, read, write, file } = fixture(t);
  const c = read('contract.json');
  delete c.quality;
  write('contract.json', c);
  assert.equal(run().quality.minimum_score, 85);
  for (const change of [
    { version: '2' },
    { unknown: true },
    { product: null },
    { components: [], ux: { ...c.ux, flows: [] } },
    { layout: { navigation: 'tabs', viewports: [360] } },
    { tokens: 'contract.json' },
    { quality: { max_repair_iterations: 4 } },
    { product: { ...c.product, users: [''] } },
  ]) {
    write('contract.json', { ...c, ...change });
    const e = run('check', 2);
    assert.ok(e.file && e.code && e.remedy && typeof e.pointer === 'string');
  }
  fs.writeFileSync(file('contract.json'), '{"x":1,"\\u0078":2}');
  assert.equal(run('check', 2).code, 'duplicate');
  fs.symlinkSync(__filename, file('escape'));
  write('contract.json', { ...c, tokens: 'escape' });
  assert.equal(run('check', 2).code, 'path');
});

test('every component state needs a complete transition or an exclusion reason', (t) => {
  const { read, write, run } = fixture(t);
  const component = read('DataTable.json');
  const states = component.states;
  const original = states.hover;
  function reject(value) {
    states.hover = value;
    write('DataTable.json', component);
    assert.match(run('check', 2).pointer, /^\/states\/hover/);
  }
  reject('pointer enters → row highlight');
  reject({ reason: ' ' });
  reject({ ...original, reason: 'conflicting' });
  reject({ ...original, events: -1 });
  for (const key of [
    'trigger',
    'output',
    'events',
    'focus',
    'recovery',
    'test',
  ]) {
    reject({ ...original, [key]: undefined });
    reject({ ...original, [key]: ' ' });
  }
  states.hover = { reason: 'Touch-only control' };
  write('DataTable.json', component);
  run();
});
