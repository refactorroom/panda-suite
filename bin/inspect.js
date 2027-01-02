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
const { checkPackage, generation } = require('./contract-checks');
function inspect({ command, destination, name, fixedDestination, goal, adlc, probeValidator }) {
  const contract = checkPackage();
  if (typeof contract === 'string')
    return failure('invalid', contract, 'Cannot verify the packaged skill contract.');
  const available = Object.keys(contract.skills).sort();
  const registry = require('../profiles.json');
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
    const installation = fixedDestination ? health(destination, contract, available).result : null;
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
        installedContract: installation?.data.generations?.[name] ?? 'unknown',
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
  const { result, state } = health(destination, contract, available);
  if (command === 'suggest')
    return require('./discovery').suggest(goal, contract, result, destination);
  const config = require('./project-config');
  const project = config.inspectProject(destination, result.data.managed);
  const { info } = project;
  result.data.checks = { frontmatter: 'ok', composition: 'ok', profiles: 'ok', config: info };
  if (['invalid', 'mismatch'].includes(info.status)) {
    result.diagnostics.push({
      code: 'PROJECT_CONFIG',
      severity: 'error',
      message: config.summary(info),
    });
    if (result.status === 'ok') {
      result.status = 'invalid';
      result.data.next = 'Review the project config and preview init before applying changes.';
    }
  }
  const release = require('./release');
  result.data.checks.release = release.health();
  if (result.data.checks.release.status !== 'ok') {
    result.diagnostics.push({ code: 'RELEASE', severity: 'error', message: release.message });
    if (result.status === 'ok') {
      result.status = 'invalid';
      result.data.next = release.message;
    }
  }
  const pins = require('./selection-lock');
  const lock = pins.health(destination, state, result.data.drift);
  result.data.checks.lock = lock;
  if (pins.blocked(lock)) {
    result.diagnostics.push({
      code: 'PROJECT_LOCK',
      severity: 'error',
      message: pins.summary(lock),
    });
    if (result.status !== 'error') {
      result.status = lock.status === 'unavailable' ? 'unavailable' : 'invalid';
      result.data.next = pins.summary(lock);
    }
  }
  const verifier = require('./verify-health');
  const check = verifier.health(project);
  result.data.checks.verifier = check;
  if (verifier.blocked(check)) {
    result.diagnostics.push({
      code: 'VERIFIER_' + check.status.toUpperCase(),
      severity: 'error',
      message: verifier.summary(check),
    });
    if (result.status === 'ok') {
      result.status = 'invalid';
      result.data.next =
        'Review the project verifier and original promise before an authorized replay.';
    }
  }
  if (probeValidator) {
    const validator = require('./validator').probeValidator();
    result.data.validator = validator;
    if (validator.operational !== 'ready') {
      result.diagnostics.push({
        code: 'VALIDATOR_' + validator.operational.toUpperCase(),
        severity: 'error',
        message: validator.reason,
      });
      if (result.status === 'ok') result.data.next = validator.reason;
      result.status = 'unavailable';
    }
  }
  return adlc ? require('./discovery').lifecycle(result, destination) : result;
}
function health(dest, contract, available) {
  let state;
  const diagnostics = [];
  const data = {
    available,
    contract: 'unknown',
    generations: {},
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
      state = parseState(raw);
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
      for (const name of data.managed) {
        data.generations[name] = data.drift.includes(name)
          ? 'drift'
          : generation(contract, name, state.skills[name]);
      }
      const labels = new Set(Object.values(data.generations));
      if (labels.has('unknown')) flag('CONTRACT', 'Unrecognized managed skill bytes.');
      if (!data.drift.length && !labels.has('unknown') && labels.size)
        data.contract = labels.size === 1 ? [...labels][0] : 'mixed';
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
    return { state, result: { status: io ? 'error' : 'invalid', data, diagnostics } };
  }
  if (!diagnostics.length) data.next = 'No recovery required.';
  return { state, result: { status: diagnostics.length ? 'invalid' : 'ok', data, diagnostics } };
}
module.exports = { inspect };
