'use strict';
const fs = require('node:fs'),
  path = require('node:path'),
  os = require('node:os');
const { spawnSync } = require('node:child_process');
const { failure } = require('./diagnostics');
const version = require('../package.json').version;
const platform = process.platform + '-' + process.arch;
// Bind the CLI to the reader sources, schemas and dependency pins even within a suite version.
const readerDigest = 'fd972f2d517255f7ba21f5f4d75f82d92e51a7c32549667ebeabaeddbe6cf39f';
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
function validatorAvailability() {
  try {
    location();
    return {
      available: true,
      version,
      platform,
      artifacts: { plan: [1, 2], worker: [1, 2], checkpoint: [1] },
    };
  } catch {
    return {
      available: false,
      reason: 'Missing or incompatible validator. Follow the manual checks.',
    };
  }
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
  const proc = spawnSync(
    path.join(dir, 'bin/python3.12'),
    [
      ...['-I', '-S', '-B', path.join(dir, 'run.py'), kind, root, file, parent ?? plan ?? ''],
      ...(bindings === undefined ? [] : [bindings]),
    ],
    { cwd: dir, env: {}, encoding: 'utf8', timeout: 30000 },
  );
  if (proc.status !== 0)
    return failure(
      'unavailable',
      'RUNTIME_FAILED',
      'Validator did not finish. Follow manual checks.',
    );
  const result = JSON.parse(proc.stdout);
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
module.exports = { validatorAvailability, validate };
