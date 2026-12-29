const test = require('node:test'),
  a = require('node:assert/strict');
const { table } = require('./fixtures/design/react/table');
test('controlled and local selection survive sorting and retry', () => {
  const schema = require('../skills/panda-design/assets/contracts/example/DataTable.json');
  a.equal(Object.keys(schema.states).length, 13);
  const rows = Array.from({ length: 10000 }, (_, i) => ({
    id: String(i),
    label: i ? 'x'.repeat(300) : null,
  }));
  const events = [],
    props = { rows, selected: ['0'], onSelectionChange: (x) => events.push(x) };
  const view = table(props);
  view.select('1');
  a.deepEqual(events, [['0', '1']]);
  a.deepEqual(view.selection(), ['0']);
  props.selected = events[0];
  view.sort();
  a.deepEqual(view.selection(), ['0', '1']);
  a.equal(view.focus, 'sort');
  props.disabled = true;
  view.select('2');
  a.equal(events.length, 1);
  a.equal(view.refresh(null), 'retry');
  a.equal(view.rows.length, 10000);
  a.equal(view.refresh([]), 'no records');
  a.equal(view.refresh([], true), 'no matches');
  const local = table({ rows });
  local.select('1');
  local.sort();
  a.deepEqual(local.selection(), ['1']);
  a.match(schema.states['focus-visible'].output, /ring/);
  const tests = Object.values(schema.states)
    .filter((s) => !s.reason)
    .map((s) => s.test);
  a.equal(new Set(tests).size, 11);
  a.equal(schema.states.selected.events, events.length);
  a.equal(schema.states.disabled.events, 0);
});
test('read-only and retry affordances use the rendered fixture policy', () => {
  const { controls } = require('./fixtures/design/react/table');
  const props = {
    rows: [],
    readOnly: true,
    error: true,
    onSelectionChange: () => a.fail('read only'),
  };
  const view = table(props);
  view.select('1');
  a.equal(controls(props).selectable, false);
  a.equal(controls(props).retry, false);
  a.equal(controls({ ...props, onRetry() {} }).retry, true);
  a.equal(controls(props).cell({ label: null }), 'Unavailable');
  a.equal(controls({ ...props, cell: (r) => r.id }).cell({ id: '42' }), '42');
});
