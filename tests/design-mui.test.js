const a = require('node:assert/strict'),
  {
    mapTheme,
  } = require('../skills/panda-design/references/adapters/mui/map.cjs');
require('node:test')('nested providers and installed slot capability', () => {
  for (const p of require('./fixtures/design/mui/projects.json')) {
    const before = structuredClone(p),
      out = mapTheme(p, '#123456');
    a.deepEqual(p, before);
    if (!p.slots) {
      a.ok(out.unsupported);
      continue;
    }
    a.deepEqual(out.providers, p.providers);
    a.equal(out.target, 'local');
    a.equal(out.root.color, 'inherit');
    a.equal(out.root['&:focus-visible'].outline, '2px solid #123456');
    a.equal(out.root['&:disabled'].opacity, 0.5);
    a.equal(out.language, p.language);
    a.deepEqual(out.events, p.events);
  }
});
require('node:test')(
  'reject nested focus callbacks instead of losing them',
  () => {
    const source = require('./fixtures/design/mui/projects.json')[0];
    for (const value of [() => ({ color: 'inherit' }), ['red'], null]) {
      a.ok(
        mapTheme({ ...source, root: { '&:focus-visible': value } }, '#123456')
          .unsupported,
      );
    }
  },
);
