'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {
  readRaw,
  parseState,
  strictJSON,
  hash,
  durable,
  verifyInstalled,
  journalName,
  stateName,
  lockName,
} = require('./state');
const { exists, equal } = require('./inventory');

function snapshot(dest, id, state, raw) {
  // A private sibling JSON archive is never a discoverable SKILL.md tree.
  const files = {};
  for (const [name, r] of Object.entries(state.skills)) {
    for (const [rel, h] of Object.entries(r.files)) {
      const key = name + '/' + rel,
        file = path.join(dest, key);
      const data = fs.readFileSync(file);
      if (hash(data) !== h) throw Error('Changed during snapshot: ' + file);
      files[key] = { bytes: data.toString('base64'), mode: fs.statSync(file).mode & 0o777 };
    }
  }
  const archive = JSON.stringify({ raw, files, id, destination: path.basename(dest) });
  const filename = '.panda-suite-' + id + '.json';
  durable(path.join(path.dirname(dest), filename), archive);
  return { id, createdAt: new Date().toISOString(), path: filename, digest: hash(archive) };
}

function sameDestination(dest, recorded) {
  const name = path.basename(dest);
  if (recorded === name) return true;
  if (typeof recorded !== 'string' || recorded.toLowerCase() !== name.toLowerCase()) return false;
  // A case-insensitive filesystem can expose the same folder under both spellings.
  // A case-folded string alone must never authorize a restore into a different one.
  const actual = fs.lstatSync(dest);
  const prior = fs.lstatSync(path.join(path.dirname(dest), recorded), { throwIfNoEntry: false });
  return prior?.isDirectory() && actual.dev === prior.dev && actual.ino === prior.ino;
}

function previous(dest, state) {
  const meta = state.previous;
  if (!meta) throw Error('No previous managed generation');
  const file = path.join(path.dirname(dest), meta.path);
  const data = readRaw(file);
  if (!data || hash(data) !== meta.digest) throw Error('Missing or corrupt snapshot: ' + file);
  const archive = strictJSON(data);
  if (
    !archive ||
    Object.keys(archive).sort().join(',') !== 'destination,files,id,raw' ||
    archive.id !== meta.id ||
    !sameDestination(dest, archive.destination) ||
    !(archive.raw === null || typeof archive.raw === 'string') ||
    !archive.files ||
    typeof archive.files !== 'object' ||
    Array.isArray(archive.files)
  )
    throw Error('Invalid snapshot identity or fields');
  const prior = parseState(archive.raw);
  const expected = {};
  for (const [name, r] of Object.entries(prior.skills)) {
    for (const [rel, h] of Object.entries(r.files)) expected[name + '/' + rel] = h;
  }
  const actual = Object.create(null);
  for (const [key, item] of Object.entries(archive.files)) {
    if (
      !item ||
      Object.keys(item).sort().join(',') !== 'bytes,mode' ||
      typeof item.bytes !== 'string' ||
      Buffer.from(item.bytes, 'base64').toString('base64') !== item.bytes ||
      !Number.isInteger(item.mode) ||
      item.mode < 0 ||
      item.mode > 0o777
    )
      throw Error('Invalid backup mode');
    actual[key] = hash(Buffer.from(item.bytes, 'base64'));
  }
  if (!equal(actual, expected)) throw Error('Snapshot file mismatch');
  return { file, prior, raw: archive.raw, files: archive.files };
}

function doctor(dest) {
  const { checkPackage, generation } = require('./contract-checks');
  const contract = checkPackage();
  if (typeof contract === 'string')
    throw Error(contract + ': Cannot verify packaged skill contract.');
  const config = require('./project-config');
  const verifier = require('./verify-health');
  const journal = path.join(dest, journalName);
  const locked = exists(path.join(dest, lockName));
  if (exists(journal)) {
    const tip = fs.lstatSync(journal).isDirectory() && readRaw(path.join(journal, 'intent.json'));
    if (tip) {
      const intent = strictJSON(tip);
      const raw = readRaw(path.join(dest, stateName));
      if ((raw === null ? null : hash(raw)) === intent.after) {
        verifyInstalled(dest, parseState(raw));
        throw Error(
          'Committed with cleanup pending. Preserve journal and compare installed files: ' +
            journal,
        );
      }
    }
    throw Error(
      'Interrupted transaction. Preserve journal and compare state.before and backup before recovery: ' +
        journal,
    );
  }
  if (locked) throw Error('Destination locked. Check owner before manual recovery: ' + dest);
  const raw = readRaw(path.join(dest, stateName));
  const state = raw ? parseState(raw) : null;
  const project = config.inspectProject(dest, state ? Object.keys(state.skills) : []);
  const { info } = project;
  console.log(config.summary(info));
  const check = verifier.health(project);
  console.log(verifier.summary(check));
  const release = require('./release');
  const local = release.health();
  console.log('Local release: ' + local.status);
  if (local.status !== 'ok') throw Error(release.message);
  const pins = require('./selection-lock');
  if (state) verifyInstalled(dest, state);
  const lock = pins.health(dest, state);
  console.log(pins.summary(lock));
  if (lock.status === 'unavailable') {
    const message = state ? pins.summary(lock) : 'No managed state: ' + dest;
    throw Object.assign(Error(message), { code: 'PIN_UNAVAILABLE' });
  }
  if (!state) throw Error('No managed state: ' + dest);
  if (state.previous) previous(dest, state);
  const labels = new Set(
    Object.entries(state.skills).map(([name, record]) => generation(contract, name, record)),
  );
  if (labels.has('unknown')) throw Error('CONTRACT: Unrecognized managed skill bytes.');
  if (pins.blocked(lock)) throw Error(pins.summary(lock));
  if (['invalid', 'mismatch'].includes(info.status))
    throw Error('Review project settings before applying changes.');
  if (verifier.blocked(check)) throw Error('Review the project verifier before replay.');
  console.log(
    'Clean managed state v' + state.schemaVersion + ' · ' + ([...labels].join(', ') || 'unknown'),
  );
}
module.exports = { doctor, snapshot, previous };
