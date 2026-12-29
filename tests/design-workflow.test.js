const a = require('node:assert/strict'),
  test = require('node:test'),
  fs = require('node:fs');
const { fixture } = require('./fixtures/design/contract/cli'),
  { sample } = require('./fixtures/design/evaluation/sample');
const {
  route,
  restore,
} = require('../skills/panda-design/references/workflows/routing/route.cjs');
test('route boundaries and reversible pilot', (t) => {
  const {dest, run} = require('./cli-fixture')(t);
  run(['install', '--skill', 'panda-design']);
  const {tree} = require('../bin/inventory');
  const before = tree(dest);
  const {route, restore} = require(dest + '/panda-design/references/workflows/routing/route.cjs');
  for (const mode of 'discover plan design system implement shadcn mui component redesign migrate audit validate repair document'.split(
    ' ',
  ))
    a.equal(route(mode).mode, mode);
  a.equal(route('build a React component').mode, 'component');
  a.equal(route('repair', { targets: 2, authorized: true }).write, false);
  a.equal(route('implement', { libraries: 2, authorized: true }).write, false);
  a.equal(
    route('do not build a React component', { authorized: true }).write,
    false,
  );
  a.equal(
    route('migrate mui shadcn', { authorized: true, targets: 0, libraries: 2 })
      .write,
    false,
  );
  const { base, pilot } = require('./fixtures/design/workflow/pilot.json');
  a.equal(pilot.api, base.api);
  const scope = { authorized: true, targets: 1, libraries: 1 };
  a.equal(route('implement', scope).write, true);
  a.equal(route('implement', Object.create(scope)).write, false);
  a.equal(route('migrate', { ...scope, libraries: 2 }).write, true);
  for (const mode of ['discover', 'plan', 'validate', 'audit'])
    a.equal(route(mode, scope).write, false);
  a.equal(route('repair', { ...scope, authorized: false }).write, false);
  a.equal(route('repair', null).write, false);
  for (const field of ['targets', 'libraries']) {
    const missing = { ...scope };
    delete missing[field];
    a.equal(route('implement', missing).write, false);
    for (const value of [null, '', -1, 0, 'unknown', '1', 2, 3, []])
      a.equal(route('implement', { ...scope, [field]: value }).write, false);
  }
  const expected = { ...base, note: 'retained' };
  for (const current of [pilot, expected, { ...pilot, provider: base.provider }])
    a.deepEqual(restore(base, Object.freeze(current), pilot), { conflict: false, proposal: expected });
  for (const current of [{ ...pilot, import: 'other' }, { ...pilot, provider: 'edited' }])
    a.deepEqual(restore(base, current, pilot), { conflict: true, proposal: current });
  for (const proof of [undefined, null, {}, { ...pilot, import: '' }])
    a.deepEqual(restore(base, pilot, proof), { conflict: true, proposal: pilot });
  a.deepEqual(restore(base, pilot), { conflict: true, proposal: pilot });
  a.deepEqual(tree(dest), before);
});
test('four adapter/language combinations, read-only results', (t) => {
  const { run, read, write, dir } = fixture(t);
  const c = read('contract.json');
  for (const language of ['swiss', 'material-3'])
    for (const library of ['shadcn', 'mui']) {
      c.design.language = language;
      c.implementation.component_library = library;
      write('contract.json', c);
      const tokens = read('tokens.json');
      tokens.base.find((x) => x.id === 'raw.corner').value =
        language === 'swiss' ? '4px' : '16px';
      write('tokens.json', tokens);
      const snapshot = () => fs.readdirSync(dir).map((f) => read(f));
      write('evidence.json', sample(run()));
      const before = snapshot();
      const resolution = run('resolve');
      a.equal(resolution.language, language);
      a.equal(resolution.adapter, library);
      for (const { roles } of resolution.scenarios) {
        const focus = roles['table.focus'].value;
        if (resolution.adapter === 'shadcn') {
          const {
            patch,
          } = require('../skills/panda-design/references/adapters/shadcn/map.cjs');
          const out = patch(
            require('./fixtures/design/shadcn/projects.json')[0],
            focus,
          );
          a.equal(out.variables['--ring'], focus);
          a.match(out.source, /client-brand focus-visible:ring-ring/);
        } else {
          const {
            mapTheme,
          } = require('../skills/panda-design/references/adapters/mui/map.cjs');
          const out = mapTheme(
            { ...require('./fixtures/design/mui/projects.json')[0], language },
            focus,
          );
          a.equal(out.root['&:focus-visible'].outline, '2px solid ' + focus);
          a.equal(out.language, language);
        }
      }
      a.equal(
        resolution.scenarios[0].roles.corner.value,
        language === 'swiss' ? '4px' : '16px',
      );
      a.equal(run('evaluate').verdict, 'pass');
      for (const mode of ['audit', 'validate'])
        a.equal(route(mode, { authorized: true }).write, false);
      a.deepEqual(snapshot(), before);
      a.equal(
        read('DataTable.json').events,
        'onSelectionChange(ids), onSort(key), onRetry()',
      );
    }
});
