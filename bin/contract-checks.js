'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { isDeepStrictEqual } = require('node:util');
const { tree, equal, directory, sourceRoot } = require('./inventory');
const { hash, strictJSON, readRaw } = require('./state');
const { resolveProfile } = require('./profiles');

// Generated from the duplicate-safe YAML and composition checks at pack time.
const contractDigest = 'a9d88573be7290323dbba2e2cc6004ed84be92f89ecc5b194a5eae0de7f50107';

function checkPackage() {
  let code = 'COMPOSITION';
  const read = name => readRaw(path.join(__dirname, name));
  try {
    const raw = read('skill-contract.json');
    if (hash(raw) !== contractDigest) return code;
    const contract = strictJSON(raw);
    const names = Object.keys(contract.skills);
    if (contract.schema_version !== 1) return code;
    code = 'PROFILE';
    const profiles = read('../profiles.json');
    if (hash(profiles) !== contract.profiles) return code;
    resolveProfile(strictJSON(profiles), 'full', names);
    code = 'CATALOG';
    if (!isDeepStrictEqual(strictJSON(read('public-catalog.json')), contract.catalog)) return code;
    const inventory = strictJSON(read('skill-inventory.json'));
    if (!isDeepStrictEqual(Object.keys(inventory).sort(), names.sort())) return code;
    code = 'COMPOSITION';
    directory(sourceRoot);
    const folders = fs.readdirSync(sourceRoot, { withFileTypes: true })
      .filter(entry => entry.isDirectory() || entry.isSymbolicLink()).map(entry => entry.name);
    if (!isDeepStrictEqual(folders.sort(), names)) return code;
    const embedded = strictJSON(read('packaged-files.json'));
    for (const name of names) {
      const { header, header_sha256, implicit, files } = contract.skills[name];
      const folder = path.join(sourceRoot, name);
      const actual = tree(folder);
      // Match the exact bytes parsed in CI. Never approximate YAML with a second parser.
      code = 'HEADER';
      const entry = fs.readFileSync(path.join(folder, 'SKILL.md'));
      const end = entry.indexOf('\n---\n');
      if (end < 0 || hash(entry.subarray(0, end + 5)) !== header_sha256 ||
          header.name !== name || header['disable-model-invocation'] !== !implicit ||
          header.tier !== (implicit ? 'discipline' : 'orchestrator') ||
          (header.metadata.invocation_mode === 'user-only') !== !implicit) return code;
      code = 'POLICY';
      const policy = 'agents/openai.yaml';
      if ((!implicit && !files[policy]) || actual[policy] !== files[policy]) return code;
      code = 'COMPOSITION';
      for (const [file, data] of Object.entries(embedded)) {
        const prefix = 'skills/' + name + '/';
        if (!file.startsWith(prefix)) continue;
        const rel = file.slice(prefix.length);
        const digest = hash(Buffer.from(data, 'base64'));
        if (digest !== files[rel]) return code;
        actual[rel] ??= digest;
      }
      if (!equal(actual, files) || !equal(inventory[name], files)) return code;
    }
    return contract;
  } catch {
    return code;
  }
}

function generation(contract, name, record) {
  const files = contract.skills[name]?.files;
  if (files && equal(record.files, files)) {
    return record.installedVersion === require('../package.json').version ? 'current' : 'unversioned';
  }
  // Both pre-tier distributions share the candidate's semver.
  const digest = hash(JSON.stringify(Object.keys(record.files).sort().map(k => [k, record.files[k]])));
  const labels = Object.keys(contract.legacy).filter(label => contract.legacy[label][name] === digest);
  // Releases can share a skill's bytes. The recorded version only picks between verified matches.
  const recorded = 'v' + record.installedVersion;
  return labels.includes(recorded) ? recorded : labels[0] ?? 'unknown';
}
module.exports = { checkPackage, generation };
