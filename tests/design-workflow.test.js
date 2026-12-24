const a = require('node:assert/strict'),
  test = require('node:test'),
  fs = require('node:fs');
const { fixture } = require('./fixtures/design/contract/cli'),
  { sample } = require('./fixtures/design/evaluation/sample');
const {
  route,
  restore,
} = require('../skills/panda-design/references/workflows/routing/route.cjs');
test('route boundaries and reversible pilot', () => {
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
  a.deepEqual(restore(base, pilot), { ...base, note: 'retained' });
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
