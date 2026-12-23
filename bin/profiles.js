'use strict';
function resolveProfile(registry, name, available) {
  const { profiles, schema_version: version } = registry;
  if (version !== 1 || !Object.hasOwn(profiles, name)) throw Error('Unknown profile: ' + name);
  const declared = new Set(),
    resolved = new Map();
  function visit(key, ancestors) {
    if (!Object.hasOwn(profiles, key) || ancestors.includes(key))
      throw Error('Invalid inheritance: ' + key);
    if (resolved.has(key)) return resolved.get(key);
    const row = profiles[key];
    for (const list of [row.members, row.extends]) {
      if (!Array.isArray(list) || new Set(list).size !== list.length)
        throw Error('Invalid profile: ' + key);
    }
    const names = new Set(row.members);
    for (const member of names) {
      if (declared.has(member) || !available.includes(member)) throw Error('Invalid member: ' + member);
      declared.add(member);
    }
    for (const parent of row.extends) {
      for (const member of visit(parent, [...ancestors, key])) names.add(member);
    }
    resolved.set(key, names);
    return names;
  }
  for (const key of Object.keys(profiles)) visit(key, []);
  if (resolved.get('full')?.size !== available.length) throw Error('Profile coverage mismatch');
  return [...resolved.get(name)].sort();
}

function select(options, available, state) {
  const managed = Object.keys(state.skills);
  const updating = options.command === 'update';
  const requested = options.profile
    ? resolveProfile(require('../profiles.json'), options.profile, available)
    : updating
      ? managed.filter((n) => available.includes(n))
      : options.all
        ? available
        : options.names;
  const out = {
    add: [],
    replace: [],
    retain: managed.filter((n) => !requested.includes(n)),
    conflicts: [],
  };
  for (const name of [...new Set(requested)].sort()) {
    if (!available.includes(name)) throw Error('Unknown skill: ' + name);
    if (!managed.includes(name)) out.add.push(name);
    else if (updating) out.replace.push(name);
    else if (options.profile) out.retain.push(name);
    else out.conflicts.push(name);
  }
  return out;
}
module.exports = { resolveProfile, select };
