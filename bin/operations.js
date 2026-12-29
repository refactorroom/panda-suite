'use strict';
const path = require('node:path');
const fs = require('node:fs');
const { directory, exists, validName, sourceRoot, equal } = require('./inventory');
const {
  readRaw,
  parseState,
  verifyInstalled,
  stateName,
  lockName,
  journalName,
} = require('./state');
const { previous, doctor } = require('./recovery');
const { transact } = require('./transactions');
const pins = require('./selection-lock');
const { select } = require('./profiles');

function run(options) {
  const dest = options.destination;
  if (dest === path.dirname(dest)) throw Error('Choose a skill directory');
  for (let p = dest; p !== path.dirname(p); p = path.dirname(p)) {
    // macOS exposes OS temp and variable data through these root-owned aliases.
    if (
      process.platform === 'darwin' &&
      ['/var', '/tmp'].includes(p) &&
      fs.realpathSync(p) === '/private' + p
    )
      continue;
    if (exists(p)) directory(p);
  }
  if (options.command === 'doctor') return doctor(dest);
  const locked = path.join(dest, lockName),
    journal = path.join(dest, journalName);
  const rollback = options.command === 'rollback';
  if ((rollback || options.command === 'update') && !exists(dest))
    throw Error('No managed state: ' + dest);
  if (exists(locked) || exists(journal)) throw Error('Locked or interrupted. Run doctor: ' + dest);
  const stateFile = path.join(dest, stateName);
  const raw = readRaw(stateFile);
  if (raw === null && (rollback || options.command === 'update'))
    throw Error('No managed state: ' + dest);
  const state = parseState(raw);
  verifyInstalled(dest, state);
  const prior = state.previous ? previous(dest, state) : null;
  const session = rollback ? null : (options.selection ?? pins.open(options));
  const guard = () => {
    if (session) pins.unchanged(session);
  };
  let plan, names;
  const refresh = [];
  if (rollback) {
    if (!prior) throw Error('No previous managed generation');
    names = Object.keys(state.skills);
    if (Object.keys(prior.prior.skills).some((n) => !names.includes(n)))
      throw Error('Invalid prior selection');
    console.log('Restore previous selection:', Object.keys(prior.prior.skills).join(', '));
  } else {
    plan = session.active ? pins.plan(session, options, state, refresh) : floating(options, state, refresh);
    if (refresh.length) plan.refresh = refresh;
    for (const name of plan.add) if (exists(path.join(dest, name))) plan.conflicts.push(name);
    if (!options.quiet && (options.dryRun || options.writeLock || options.repin))
      console.log(JSON.stringify({ destination: dest, ...plan }));
    if (plan.conflicts.length) throw Error('Skill already exists: ' + plan.conflicts.join(', '));
    if (options.approvedPlan && JSON.stringify(plan) !== options.approvedPlan)
      throw Error('Managed selection changed. Preview again.');
    names = [...plan.add, ...plan.replace];
  }
  guard();
  if (
    !options.dryRun &&
    (rollback || names.length || refresh.length || (plan.lock && plan.lock.action !== 'retain'))
  ) {
    fs.mkdirSync(dest, { recursive: true });
    fs.mkdirSync(locked);
    try {
      if (exists(journal)) throw Error('Interrupted transaction: ' + journal);
      if (readRaw(stateFile) !== raw) throw Error('Managed state changed. Preview again.');
      verifyInstalled(dest, state);
      if (prior) previous(dest, state);
      guard();
      if (names.length || refresh.length || rollback)
        transact(dest, raw, state, names, rollback ? prior : null, prior, guard, refresh);
      if (plan?.lock) {
        try {
          const committed = readRaw(stateFile);
          pins.publish(session, plan.lock, () => {
            if (readRaw(stateFile) !== committed) throw Error('Managed state changed.');
            const installed = parseState(committed);
            verifyInstalled(dest, installed);
            if (installed.previous) previous(dest, installed);
            return installed;
          });
        } catch (error) {
          throw Error(
            'Managed installation complete. Project lock incomplete. Preserve edits and preview again. ' +
              error.message,
          );
        }
      }
    } finally {
      fs.rmdirSync(locked);
    }
  }
  if (rollback) {
    const config = require('./project-config');
    const info = config.health(dest, Object.keys(prior.prior.skills));
    if (!['absent', 'not-applicable'].includes(info.status))
      console.log('Project files preserved.', config.summary(info));
    const lock = pins.health(dest, prior.prior);
    if (!['absent', 'not-applicable'].includes(lock.status))
      console.log('Project files preserved.', pins.summary(lock));
  } else if (!options.dryRun) {
    for (const n of names) console.log((plan.add.includes(n) ? 'Installed ' : 'Updated ') + n);
    for (const name of refresh) console.log('Refreshed version ' + name);
    if (names.length || refresh.length) console.log('Panda Suite ' + require('../package.json').version);
    if (plan.lock) console.log('Project lock:', plan.lock.action);
  }
  return plan;
}

function floating(options, state, refresh) {
  const available = fs
    .readdirSync(sourceRoot)
    .filter((n) => validName(n) && exists(path.join(sourceRoot, n, 'SKILL.md')))
    .sort();
  const plan = select(options, available, state);
  const expected = require('./skill-inventory.json');
  plan.replace = plan.replace.filter((name) => {
    if (!expected[name]) throw Error('No inventory: ' + name);
    if (!equal(expected[name], state.skills[name].files)) return true;
    if (state.skills[name].installedVersion !== require('../package.json').version) refresh.push(name);
    plan.retain.push(name);
    return false;
  });
  for (const name of plan.retain) {
    if (!available.includes(name))
      console.log('Skipped ' + name + ': absent from package; retained');
  }
  return plan;
}
module.exports = { run };
