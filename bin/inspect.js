'use strict';
const path = require('node:path');
const { directory, exists } = require('./inventory');
const {
  parseState,
  readRaw,
  stateName,
  journalName,
  lockName,
  verifyInstalled,
} = require('./state');
const { previous } = require('./recovery');
const { failure } = require('./diagnostics');
const { resolveProfile } = require('./profiles');
const registry = require('../profiles.json');
const available = Object.keys(require('./skill-inventory.json')).sort();
function inspect({ command, destination, name, fixedDestination }) {
  const profiles = Object.keys(registry.profiles)
    .sort()
    .map((key) => ({
      name: key,
      extends: registry.profiles[key].extends,
      members: resolveProfile(registry, key, available),
    }));
  for (const profile of profiles) profile.count = profile.members.length;
  if (command === 'profiles') return { status: 'ok', data: { profiles } };
  if (command === 'explain') {
    const catalog = require('./public-catalog.json');
    if (!Object.hasOwn(catalog, name)) return failure('invalid', 'UNKNOWN_SKILL', 'Unknown skill.');
    let managed = null;
    const installation = fixedDestination ? health(destination) : null;
    if (installation) managed = installation.data.managed;
    const entry = catalog[name];
    return {
      status: installation?.diagnostics.some((d) => d.code !== 'NO_STATE')
        ? installation.status
        : 'ok',
      diagnostics: installation?.diagnostics.filter((d) => d.code !== 'NO_STATE') ?? [],
      data: {
        name,
        ...entry,
        profiles: profiles.filter((p) => p.members.includes(name)).map((p) => p.name),
        managed: managed?.includes(name) ?? null,
        hostDiscovery: 'unknown',
        collaboration: entry.collaborators.map((skill) => ({
          skill,
          managed: managed?.includes(skill) ?? null,
        })),
        fallback: entry.collaborators.length
          ? 'Disclose missing collaborators and perform their checks inline.'
          : 'Use standalone guidance.',
        authority: 'Advisory only. No permission to write or execute.',
      },
    };
  }
  return health(destination);
}
function health(dest) {
  const diagnostics = [];
  const data = {
    available,
    managed: null,
    drift: null,
    locked: null,
    journal: null,
    archive: 'unknown',
    schemaVersion: null,
    packageVersion: null,
    validator: require('./validator').validatorAvailability(),
    next: 'Preserve state and resolve diagnostics before changes.',
  };
  const flag = (code, message) => diagnostics.push({ code, message, severity: 'error' });
  try {
    for (let p = dest; p !== path.dirname(p); p = path.dirname(p)) {
      if (
        process.platform === 'darwin' &&
        ['/tmp', '/var'].includes(p) &&
        require('node:fs').realpathSync(p) === '/private' + p
      )
        continue;
      if (exists(p)) directory(p);
    }
    data.locked = exists(path.join(dest, lockName));
    data.journal = exists(path.join(dest, journalName));
    if (data.locked) flag('LOCKED', 'Check writer ownership.');
    if (data.journal) flag('INTERRUPTED', 'Preserve journal and compare backups.');
    const raw = readRaw(path.join(dest, stateName));
    if (raw === null) flag('NO_STATE', 'No managed installation.');
    else {
      const state = parseState(raw);
      data.schemaVersion = state.schemaVersion;
      data.packageVersion = state.packageVersion;
      data.managed = Object.keys(state.skills).sort();
      data.drift = data.managed.filter((name) => {
        try {
          verifyInstalled(dest, { skills: { [name]: state.skills[name] } });
          return false;
        } catch (error) {
          if (['EACCES', 'EIO', 'EPERM'].includes(error.code)) throw error;
          return true;
        }
      });
      if (data.drift.length) flag('DRIFT', 'Compare managed files with a backup.');
      data.archive = 'none';
      if (state.previous) {
        try {
          previous(dest, state);
          data.archive = 'verified';
        } catch (error) {
          if (['EACCES', 'EIO', 'EPERM'].includes(error.code)) throw error;
          data.archive = 'invalid';
          flag('ARCHIVE', 'Preserve the recovery archive.');
        }
      }
    }
  } catch (err) {
    const io = ['EACCES', 'EIO', 'EPERM'].includes(err.code);
    flag(io ? 'IO_ERROR' : 'INVALID_STATE', 'Cannot verify managed state.');
    return { status: io ? 'error' : 'invalid', data, diagnostics };
  }
  if (!diagnostics.length) data.next = 'No recovery required.';
  return { status: diagnostics.length ? 'invalid' : 'ok', data, diagnostics };
}
module.exports = { inspect };
