'use strict';

// Use the exact approved archive for post-build checks. Ordinary CI tests a source pack.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');

function verifiedCandidate(env = process.env) {
  const { PANDA_CANDIDATE_TGZ: file, PANDA_CANDIDATE_SHA256: digest } = env;
  if (file === undefined && digest === undefined && env.PANDA_CANDIDATE_COMMIT === undefined)
    return null;
  assert.ok(file && path.isAbsolute(file) && fs.lstatSync(file).isFile(), 'Missing candidate archive');
  assert.match(digest || '', /^[0-9a-f]{64}$/, 'Missing candidate digest');
  assert.match(env.PANDA_CANDIDATE_COMMIT || '', /^(?!0{40}$)[0-9a-f]{40}$/,
    'Missing trusted candidate commit');
  const bytes = fs.readFileSync(file);
  assert.equal(createHash('sha256').update(bytes).digest('hex'), digest, 'Candidate digest mismatch');
  return bytes;
}

function checkIdentity(bin) {
  const { current } = require(path.join(bin, 'release.js')).identity();
  assert.equal(current.version, require('../package.json').version);
  assert.match(current.commit || '', /^[0-9a-f]{40}$/, 'Expected a release-bound candidate');
  assert.equal(current.commit, process.env.PANDA_CANDIDATE_COMMIT);
  assert.equal(current.inventory_sha256, require('../bin/release-index.json').inventory_sha256);
}

module.exports = { verifiedCandidate, checkIdentity };
