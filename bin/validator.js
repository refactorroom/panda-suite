'use strict';
const fs = require('node:fs'),
  path = require('node:path'),
  os = require('node:os');
const { spawnSync } = require('node:child_process');
const { isDeepStrictEqual } = require('node:util');
const { failure } = require('./diagnostics');
const version = require('../package.json').version;
const platform = process.platform + '-' + process.arch;
// Bind the CLI to the reader sources, schemas and dependency pins even within a suite version.
const readerDigest = 'e0c87e3f36259886a45975cf8f33c3583a76b906b599c08ca13379776c7e4721';
const { hash: sha256, strictJSON } = require('./state');
function location() {
  const home = fs.realpathSync(os.homedir());
  const dir = path.join(home, '.panda-suite', 'validators', version, platform);
  if (fs.realpathSync(dir) !== dir) throw Error();
  for (const name of ['runtime.json', 'bin/python3.12', 'run.py']) {
    const file = path.join(dir, name);
    if (fs.realpathSync(file) !== file || !fs.statSync(file).isFile()) throw Error();
  }
  fs.accessSync(path.join(dir, 'bin/python3.12'), fs.constants.X_OK);
  const info = strictJSON(fs.readFileSync(path.join(dir, 'runtime.json'), 'utf8'));
  if (info.version !== version || info.platform !== platform || !/^3\.12\./.test(info.python))
    throw Error();
  if (sha256(JSON.stringify([info.dependencies, info.readers])) !== readerDigest) throw Error();
  for (const [name, expected] of Object.entries(info.readers)) {
    const file = path.join(dir, name);
    if (
      fs.realpathSync(file) !== file ||
      !fs.statSync(file).isFile() ||
      sha256(fs.readFileSync(file)) !== expected
    )
      throw Error();
  }
  return dir;
}
const artifacts = { plan: [1, 2], worker: [1, 2], checkpoint: [1] };
// Passive. Compatible bytes do not show that the interpreter or its imports work.
function validatorAvailability() {
  try {
    location();
    return {
      available: true,
      operational: 'untested',
      version,
      platform,
      artifacts,
    };
  } catch {
    return {
      available: false,
      operational: 'unavailable',
      reason: 'Missing or incompatible validator. Follow the manual checks.',
    };
  }
}
// Run only the located bundle, isolated from PATH, the project and its environment.
function launch(dir, args) {
  const proc = spawnSync(
    path.join(dir, 'bin/python3.12'),
    ['-I', '-S', '-B', path.join(dir, 'run.py'), ...args],
    { cwd: dir, env: {}, encoding: 'utf8', timeout: 30000 },
  );
  if (!proc.pid) return { started: false };
  try {
    if (proc.status === 0) return { started: true, reply: strictJSON(proc.stdout) };
  } catch {
    // Anything but one JSON document is a runtime failure.
  }
  return { started: true };
}
// Explicit and current-operation only. Never store the outcome as later readiness.
function probeValidator() {
  const found = validatorAvailability();
  if (!found.available) return found;
  let run;
  try {
    run = launch(location(), ['probe']);
  } catch {
    run = { started: false };
  }
  const identity = { version, platform, readerDigest, artifacts };
  if (isDeepStrictEqual(run.reply, { status: 'ok', data: identity, diagnostics: [] }))
    return { ...found, operational: 'ready', readerDigest };
  return {
    ...found,
    operational: run.started ? 'failed' : 'unavailable',
    reason: run.started
      ? 'Validator failed its fixed controls. Follow the manual checks.'
      : 'Validator could not start. Follow the manual checks.',
  };
}
function validate({ kind, root, file, parent, plan, bindings }) {
  let dir;
  try {
    dir = location();
  } catch {
    return failure(
      'unavailable',
      'UNAVAILABLE',
      'Use the matching offline validator or follow manual checks.',
    );
  }
  const { reply: result } = launch(dir, [
    ...[kind, root, file, parent ?? plan ?? ''],
    ...(bindings === undefined ? [] : [bindings]),
  ]);
  if (!result?.data || !Array.isArray(result.diagnostics))
    return failure(
      'unavailable',
      'RUNTIME_FAILED',
      'Validator did not finish. Follow manual checks.',
    );
  if (result.status === 'invalid' && !result.diagnostics.length)
    return failure('invalid', 'INVALID_ARTIFACT', 'Check the artifact, context and project paths.');
  if (result.status === 'error' && !result.diagnostics.length)
    return failure('error', 'IO_ERROR', 'Cannot read required inputs.');
  if (result.data.budget_warning)
    result.diagnostics = [
      { code: 'BRIEF_BUDGET', severity: 'warning', message: 'Brief exceeds 350 estimated tokens.' },
    ];
  return result;
}
module.exports = { validatorAvailability, probeValidator, validate };
