import { invalid } from './contract.mjs';
export function resolveTokens({ contract: c, tokens, components }) {
  const fail = (message) => invalid(c.tokens, '/base', message);
  const groups = new Map();
  for (const { when, tokens: list } of [
    { when: 'base', tokens: tokens.base },
    ...tokens.overrides,
  ]) {
    if (
      groups.has(when) ||
      !/^(base|brand|light|dark|high-contrast|compact|comfortable|spacious|reduced|min:[1-9]\d*)$/.test(
        when,
      )
    )
      fail('Use unique supported override ' + when);
    const group = new Map();
    groups.set(when, group);
    for (const t of list) {
      const base = groups.get('base').get(t.id);
      if (
        group.has(t.id) ||
        (when !== 'base' &&
          (!base || base.type !== t.type || base.layer !== t.layer))
      )
        fail('Check ID, layer and type of ' + t.id);
      if (t.layer === 'primitive' ? !t.value || t.ref : !t.ref || t.value)
        fail('Use literal primitives and aliases only for ' + t.id);
      group.set(t.id, { ...t, origin: when });
    }
  }
  const base = groups.get('base');
  for (const group of groups.values())
    for (const t of group.values()) {
      if (t.ref) {
        const target = base.get(t.ref);
        if (
          target?.type !== t.type ||
          target.layer !== (t.layer === 'component' ? 'semantic' : 'primitive')
        )
          fail('Invalid alias ' + t.id + ' → ' + t.ref);
      }
    }
  for (const component of components)
    for (const id of component.tokens)
      if (base.get(id)?.layer !== 'component')
        fail('Missing component token ' + id);
  const points = [...groups.keys()]
    .filter((x) => x.startsWith('min:'))
    .sort((a, b) => Number(a.slice(4)) - Number(b.slice(4)));
  const scenarios = [];
  for (const scheme of c.design.theme === 'system'
    ? ['light', 'dark']
    : [c.design.theme])
    for (const width of [...c.layout.viewports].sort((a, b) => a - b))
      for (const reduced of [false, true]) {
        const merged = new Map(base);
        for (const key of [
          'brand',
          scheme,
          c.product.density,
          ...points.filter((x) => Number(x.slice(4)) <= width),
          ...(reduced ? ['reduced'] : []),
        ])
          for (const [id, t] of groups.get(key) ?? []) merged.set(id, t);
        const roles = Object.fromEntries(
          [...merged.keys()].sort().map((id) => {
            let t = merged.get(id);
            const chain = [];
            while (t.ref) {
              chain.push([t.id, t.origin]);
              t = merged.get(t.ref);
            }
            return [
              id,
              {
                value: t.value,
                type: t.type,
                origin: t.origin,
                chain: [...chain, [t.id, t.origin]],
              },
            ];
          }),
        );
        scenarios.push({ scheme, width, reduced, roles });
      }
  return scenarios;
}
