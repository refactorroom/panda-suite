import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
export function invalid(file, pointer, remedy, code = 'invalid') {
  throw Object.assign(new Error(remedy), { file, pointer, code });
}
// JSON.parse checks syntax first. Scan decoded member names before using its last-key-wins result.
function read(file) {
  let text, data;
  try {
    text = fs.readFileSync(file, 'utf8');
    data = JSON.parse(text);
  } catch {
    invalid(file, '', 'Supply readable JSON without comments');
  }
  const stack = [];
  for (const [token] of text.matchAll(/"(?:\\.|[^"\\])*"\s*:?|[{}]/g)) {
    if (token === '{') stack.push(new Set());
    else if (token === '}') stack.pop();
    else if (token.endsWith(':')) {
      const name = JSON.parse(token.slice(0, -1)),
        keys = stack.at(-1);
      if (keys.has(name))
        invalid(file, '/' + name, 'Remove duplicate property', 'duplicate');
      keys.add(name);
    }
  }
  return data;
}
export const asset = (name) =>
  JSON.parse(
    fs.readFileSync(new URL('../assets/' + name + '.json', import.meta.url)),
  );
// Only the vocabulary used in the shipped schemas is supported.
function validate(s, v, file, p = '', defs = s.$defs) {
  if (s.$ref === '#/$defs/state') {
    // The closed transition and exclusion shapes have disjoint required keys.
    const [transition, exclusion] = defs.state.oneOf;
    s = v && Object.hasOwn(v, 'reason') ? exclusion : transition;
  }
  const fail = (why) => invalid(file, p, why);
  if (s.enum) {
    if (!s.enum.includes(v)) fail('Choose ' + s.enum.join(', '));
    return;
  }
  if (s.type === 'object') {
    if (!v || Array.isArray(v) || typeof v !== 'object')
      fail('Supply an object');
    for (const k of s.required ?? [])
      if (!Object.hasOwn(v, k))
        invalid(file, p + '/' + k, 'Supply required property');
    if (s.properties)
      for (const [k, value] of Object.entries(v)) {
        if (!Object.hasOwn(s.properties, k))
          invalid(file, p + '/' + k, 'Remove unknown property');
        validate(s.properties[k], value, file, p + '/' + k, defs);
      }
  } else if (s.type === 'array') {
    if (!Array.isArray(v) || v.length < s.minItems)
      fail('Supply array with at least ' + s.minItems + ' items');
    if (s.uniqueItems && new Set(v.map(digest)).size !== v.length)
      fail('Remove duplicate entries');
    v.forEach((x, i) => validate(s.items, x, file, p + '/' + i, defs));
  } else if (s.type === 'integer') {
    if (!Number.isInteger(v) || v < s.minimum || v > s.maximum)
      fail('Use integer ' + s.minimum + '..' + s.maximum);
  } else if (s.type !== 'string' || typeof v !== 'string' || !v.trim())
    fail('Supply nonempty text');
}
export function typed(file, kind) {
  const data = read(file);
  validate(asset('contracts/' + kind + '.schema'), data, file);
  return data;
}
export function digest(data) {
  return createHash('sha256')
    .update(
      JSON.stringify(data, (_, v) =>
        v && typeof v === 'object' && !Array.isArray(v)
          ? Object.fromEntries(
              Object.keys(v)
                .sort()
                .map((k) => [k, v[k]]),
            )
          : v,
      ),
    )
    .digest('hex');
}
export function loadContract(file) {
  const c = typed(file, 'design'),
    root = path.dirname(fs.realpathSync(file));
  const seen = new Set([fs.realpathSync(file)]);
  function link(name, kind, pointer) {
    let target;
    try {
      target = fs.realpathSync(path.resolve(root, name));
    } catch {
      invalid(file, pointer, 'Supply existing ' + name);
    }
    if (
      path.isAbsolute(name) ||
      !target.startsWith(root + path.sep) ||
      seen.has(target) ||
      !fs.statSync(target).isFile()
    )
      invalid(
        file,
        pointer,
        'Use distinct sibling files without cycles',
        'path',
      );
    seen.add(target);
    return typed(target, kind);
  }
  c.quality = {
    minimum_score: 85,
    block_critical_failures: true,
    visual_regression: 'enabled',
    max_repair_iterations: 3,
    ...c.quality,
  };
  if (c.quality.visual_regression === 'disabled' && !c.quality.rationale)
    invalid(file, '/quality/rationale', 'Explain visual exclusion');
  if (c.layout.navigation !== c.ux.navigation)
    invalid(file, '/ux/navigation', 'Align navigation');
  const tokens = link(c.tokens, 'tokens', '/tokens'),
    components = c.components.map((n, i) =>
      link(n, 'component', '/components/' + i),
    ),
    flows = c.ux.flows.map((n, i) => link(n, 'flow', '/ux/flows/' + i));
  const ids = [...components, ...flows].map((x) => x.id);
  if (!ids.length || new Set(ids).size !== ids.length)
    invalid(file, '/components', 'Supply uniquely named subjects');
  for (const f of flows)
    for (const key of ['id', 'test'])
      if (new Set(f.branches.map((b) => b[key])).size !== f.branches.length)
        invalid(f.id, '/branches', 'Use distinct ' + key);
  for (const e of c.exceptions ?? [])
    if (
      !/^\d{4}-\d\d-\d\d$/.test(e.expires) ||
      !Number.isFinite(Date.parse(e.expires)) ||
      new Date(e.expires).toISOString().slice(0, 10) !== e.expires
    )
      invalid(file, '/exceptions', 'Use a valid YYYY-MM-DD expiry');
  const bundle = { contract: c, tokens, components, flows };
  return { ...bundle, digest: digest(bundle) };
}
