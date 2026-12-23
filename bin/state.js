'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { validName, exists, checked } = require('./inventory');
const stateName = '.panda-suite-state.json';
const lockName = '.panda-suite-lock';
const journalName = '.panda-suite-transaction';
const hash = (data) => crypto.createHash('sha256').update(data).digest('hex');
const semver = /^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.+-]+)?$/;
const hex = /^[a-f0-9]{64}$/;
const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
const object = (x) => x !== null && typeof x === 'object' && !Array.isArray(x);

function strictJSON(data) {
  // JSON.parse validates the grammar, but silently keeps only the last duplicate key.
  let parsed;
  try {
    parsed = JSON.parse(data);
  } catch {
    throw Error('Invalid JSON in managed data');
  }
  const stack = [];
  for (const match of data.matchAll(/"(?:[^"\\]|\\.)*"|[{}]/g)) {
    const token = match[0];
    if (token === '{') stack.push(new Set());
    else if (token === '}') stack.pop();
    else if (/^\s*:/.test(data.slice(match.index + token.length))) {
      const key = JSON.parse(token);
      if (stack.at(-1).has(key)) throw Error('Duplicate managed key');
      stack.at(-1).add(key);
    }
  }
  return parsed;
}

function parseState(raw) {
  if (raw === null)
    return { schemaVersion: 1, packageVersion: require('../package.json').version, skills: {} };
  const state = strictJSON(raw);
  if (
    !object(state) ||
    ![1, 2].includes(state.schemaVersion) ||
    typeof state.packageVersion !== 'string' ||
    !semver.test(state.packageVersion) ||
    !object(state.skills)
  )
    throw Error('Invalid or unsupported state');
  const allowed = ['schemaVersion', 'packageVersion', 'skills'];
  if (state.schemaVersion === 2) allowed.push('transactionId', 'previous');
  if (Object.keys(state).some((k) => !allowed.includes(k))) throw Error('Invalid managed state fields');
  if (state.schemaVersion === 2) {
    const p = state.previous;
    if (
      typeof state.transactionId !== 'string' ||
      !uuid.test(state.transactionId) ||
      (p !== null &&
        (!object(p) ||
          p.id !== state.transactionId ||
          Object.keys(p).sort().join(',') !== 'createdAt,digest,id,path' ||
          p.path !== '.panda-suite-' + p.id + '.json' ||
          typeof p.digest !== 'string' ||
          !hex.test(p.digest) ||
          typeof p.createdAt !== 'string' ||
          !Number.isFinite(Date.parse(p.createdAt))))
    ) {
      throw Error('Invalid transaction metadata');
    }
  }
  for (const [name, r] of Object.entries(state.skills)) {
    if (
      !validName(name) ||
      !object(r) ||
      !object(r.files) ||
      !Object.hasOwn(r.files, 'SKILL.md') ||
      (state.schemaVersion === 2 && r.installedVersion !== null && !semver.test(r.installedVersion))
    ) {
      throw Error('Invalid managed entry: ' + name);
    }
    for (const [rel, h] of Object.entries(r.files)) {
      if (
        /[\\:\0]/.test(rel) ||
        rel.split('/').some((p) => !p || p === '.' || p === '..') ||
        typeof h !== 'string' ||
        !hex.test(h)
      ) {
        throw Error('Unsafe managed path or digest');
      }
    }
  }
  return state;
}

function readRaw(file) {
  if (!exists(file)) return null;
  if (!fs.lstatSync(file).isFile()) throw Error('Unsafe file: ' + file);
  return fs.readFileSync(file, 'utf8');
}
function verifyInstalled(dest, state) {
  for (const [name, r] of Object.entries(state.skills)) checked(path.join(dest, name), r.files);
}
function durable(file, data) {
  const fd = fs.openSync(file, 'wx', 0o600);
  try {
    fs.writeFileSync(fd, data);
    fs.fsyncSync(fd);
  } finally {
    fs.closeSync(fd);
  }
}
module.exports = {
  readRaw,
  parseState,
  strictJSON,
  hash,
  verifyInstalled,
  durable,
  stateName,
  lockName,
  journalName,
};
