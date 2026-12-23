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
    archive.destination !== path.basename(dest) ||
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
          'Committed with cleanup pending. Preserve journal and compare installed files: ' + journal,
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
  if (!raw) throw Error('No managed state: ' + dest);
  const state = parseState(raw);
  verifyInstalled(dest, state);
  if (state.previous) previous(dest, state);
  console.log('Clean managed state v' + state.schemaVersion);
}
module.exports = { doctor, snapshot, previous };
