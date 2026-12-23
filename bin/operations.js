'use strict';
const path = require('node:path');
const fs = require('node:fs');
const { directory, exists, validName, sourceRoot, equal } = require('./inventory');
const { readRaw, parseState, verifyInstalled, stateName, lockName, journalName } = require('./state');
const { previous, doctor } = require('./recovery');
const { transact } = require('./transactions');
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
  if (!options.dryRun) {
    fs.mkdirSync(dest, { recursive: true });
    fs.mkdirSync(locked);
  }
  try {
    if (exists(journal)) throw Error('Interrupted transaction: ' + journal);
    const raw = readRaw(path.join(dest, stateName));
    if (raw === null && (rollback || options.command === 'update'))
      throw Error('No managed state: ' + dest);
    const state = parseState(raw);
    verifyInstalled(dest, state);
    const prior = state.previous ? previous(dest, state) : null;
    if (rollback) {
      if (!prior) throw Error('No previous managed generation');
      const names = Object.keys(state.skills);
      if (Object.keys(prior.prior.skills).some((n) => !names.includes(n)))
        throw Error('Invalid prior selection');
      console.log('Restore previous selection:', Object.keys(prior.prior.skills).join(', '));
      if (!options.dryRun) transact(dest, raw, state, names, prior, prior);
      return;
    }
    const available = fs
      .readdirSync(sourceRoot)
      .filter((n) => validName(n) && exists(path.join(sourceRoot, n, 'SKILL.md')))
      .sort();
    const plan = select(options, available, state);
    const expected = require('./skill-inventory.json');
    for (const name of plan.add) if (exists(path.join(dest, name))) plan.conflicts.push(name);
    plan.replace = plan.replace.filter((name) => {
      if (!expected[name]) throw Error('No inventory: ' + name);
      if (!equal(expected[name], state.skills[name].files)) return true;
      plan.retain.push(name);
      return false;
    });
    for (const name of plan.retain) {
      if (!available.includes(name)) console.log('Skipped ' + name + ': absent from package; retained');
    }
    if (options.dryRun) console.log(JSON.stringify({ destination: dest, ...plan }));
    if (plan.conflicts.length) throw Error('Skill already exists: ' + plan.conflicts.join(', '));
    const names = [...plan.add, ...plan.replace];
    if (options.dryRun || !names.length) return;
    transact(dest, raw, state, names, null, prior);
    for (const n of names) console.log((plan.add.includes(n) ? 'Installed ' : 'Updated ') + n);
    console.log('Panda Suite ' + require('../package.json').version);
  } finally {
    if (!options.dryRun) fs.rmdirSync(locked);
  }
}
module.exports = { run };
