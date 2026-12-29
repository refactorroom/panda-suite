'use strict';
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { fork } = require('node:child_process');
const { createHash, randomUUID } = require('node:crypto');
const { isDeepStrictEqual } = require('node:util');
const { setTimeout: delay } = require('node:timers/promises');

const digest = (value) => createHash('sha256').update(value).digest('hex');
const check = (ok, message) => {
  if (!ok) throw Error(message);
};

const slug = /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/;
const stat = (file) => fs.lstatSync(file, { throwIfNoEntry: false });

function decode(bytes) {
  return new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes);
}
function strictJSON(data) {
  // JSON.parse validates the grammar, but silently keeps only the last duplicate key.
  let parsed;
  try {
    parsed = JSON.parse(data, (_, value) => {
      check(
        value !== null &&
          (typeof value !== 'number' || Math.abs(value) <= Number.MAX_SAFE_INTEGER),
        'Invalid verifier value',
      );
      return value;
    });
  } catch {
    throw Error('Invalid JSON in verifier data');
  }
  const stack = [];
  for (const match of data.matchAll(/"(?:[^"\\]|\\.)*"|[{}]/g)) {
    const token = match[0];
    if (token === '{') stack.push(new Set());
    else if (token === '}') stack.pop();
    else if (/^\s*:/.test(data.slice(match.index + token.length))) {
      const key = JSON.parse(token);
      if (stack.at(-1).has(key)) throw Error('Duplicate verifier key');
      stack.at(-1).add(key);
    }
  }
  return parsed;
}

function buildMap(app, input, inventory, root = process.cwd()) {
  check(typeof app === 'string' && slug.test(app) && app.length <= 48, 'Invalid app slug');
  check(Array.isArray(input) && input.length > 0 && input.length <= 32, 'Missing features');
  const sources = {};
  const ids = new Set();
  const features = input.map((f) => {
    const { id, entry, preconditions, readiness, action, expectation, state, probe } = f;
    check(
      Object.keys(f).every((k) =>
        [
          'id',
          'entry',
          'preconditions',
          'readiness',
          'action',
          'expectation',
          'state',
          'probe',
        ].includes(k),
      ),
      'Unsupported feature field',
    );
    const cli = Array.isArray(action);
    check(
      typeof id === 'string' && slug.test(id) && id.length <= 64 && !ids.has(id),
      'Invalid or duplicate feature',
    );
    ids.add(id.toLowerCase());
    check(typeof entry === 'string', 'Unknown entry');
    const file = path.join(root, entry);
    check(
      !path.isAbsolute(entry) &&
        /^[\w./-]+\.[cm]?js$/.test(entry) &&
        !entry.split('/').some((p) => !p || p.startsWith('.')) &&
        (!inventory || inventory.files.some((file) => file.path === entry)) &&
        fs.realpathSync(file) === file &&
        fs.lstatSync(file).isFile(),
      'Unknown entry',
    );
    const text = (s) => typeof s === 'string' && s.trim() && !/\p{C}/u.test(s);
    const valid = cli
      ? (v) => Array.isArray(v) && v.length && v.every(text)
      : (v) => text(v) && /^\/[a-zA-Z0-9_/-]*$/.test(v) && !v.startsWith('//');
    check(
      text(preconditions) &&
        text(expectation) &&
        state != null &&
        valid(readiness) &&
        valid(action) &&
        text(probe),
      'Incomplete feature or readiness',
    );
    sources[entry] = digest(fs.readFileSync(file));
    return {
      id,
      entry,
      preconditions,
      boot: cli ? 'none' : ['node', entry],
      readiness,
      probe,
      action,
      expectation,
      state,
      evidence: 'output and VERIFY_STATE JSON',
      teardown: 'await owned exits and retain private evidence',
    };
  });
  const manifest = path.join(root, 'package.json');
  if (stat(manifest)) {
    check(stat(manifest).isFile(), 'Unsafe package file');
    sources['package.json'] = digest(fs.readFileSync(manifest));
  }
  const revision = digest(JSON.stringify(sources));
  return { schema_version: 1, app, revision, sources, features };
}

// The capability to stop a process is its live ChildProcess object. Logs and
// numeric IDs never supply that capability, even after PID reuse.
const owned = new Set();
async function stop(child) {
  check(owned.has(child), 'Unknown child handle');
  const live = () => child.exitCode === null && child.signalCode === null;
  const exit = new Promise((resolve) => child.once('exit', resolve));
  if (live()) child.kill('SIGTERM');
  if (live()) await Promise.race([exit, delay(1500, null, { ref: false })]);
  if (live()) child.kill('SIGKILL');
  if (live()) await Promise.race([exit, delay(1500, null, { ref: false })]);
  check(!live() && child.signalCode !== 'SIGKILL', 'Unconfirmed teardown');
  owned.delete(child);
}

// Drift can replay one feature from a larger approved source set.
function verifySources(sources) {
  const message = 'Source revision changed';
  check(Object.hasOwn(sources, 'package.json') === Boolean(stat('package.json')), message);
  for (const [entry, expected] of Object.entries(sources)) {
    const file = path.resolve(entry);
    check(
      stat(file)?.isFile() &&
        fs.realpathSync(file) === file &&
        digest(fs.readFileSync(file)) === expected,
      message,
    );
  }
}

const statePath = (folder, feature) => path.join(folder, feature.id + '.json');

function verifyState(file, feature, record) {
  check(stat(file)?.isFile() && fs.realpathSync(file) === file, 'Missing or unsafe persisted state');
  const state = strictJSON(decode(fs.readFileSync(file)));
  if (record) record.state = state;
  check(isDeepStrictEqual(state, feature.state), 'Unexpected persisted state');
}

async function runFeature(feature, sources, folder, signal, record) {
  const { entry, boot, action, readiness, expectation } = feature;
  const state = statePath(folder, feature);
  const token = randomUUID();
  const env = {
    VERIFY_STATE: state,
    VERIFY_TOKEN: token,
    PORT: '0',
    HOST: '127.0.0.1',
    HOME: folder,
  };
  function beforeAction() {
    signal.throwIfAborted();
    check(!fs.lstatSync(state, { throwIfNoEntry: false }), 'State already exists before action');
  }
  async function launch(args, server = false) {
    signal.throwIfAborted();
    verifySources(sources);
    const child = fork(path.resolve(entry), args, { env, execArgv: [], silent: true });
    if (child.pid) owned.add(child);
    record.processes.push({ pid: child.pid });
    child.stdin.end();
    child.stderr.resume();
    return new Promise((resolve, reject) => {
      let output = '';
      child.stdout.setEncoding('utf8');
      child.stdout.on('data', (s) => {
        if (output.length < 65536) output += s;
        if (output.length >= 65536) reject(Error('Output too large'));
      });
      child.once('error', reject);
      child.once('close', (code) => {
        if (server || code !== 0) reject(Error('Entry failed or exited before readiness'));
        else resolve(output.replace(/\r?\n$/, ''));
      });
      if (server)
        child.once('message', (message) => {
          if (
            message?.token !== token ||
            !Number.isInteger(message.port) ||
            message.port < 1 ||
            message.port > 65535
          )
            reject(Error('Invalid listener identity'));
          else resolve(message.port);
        });
    });
  }
  if (boot === 'none') {
    record.probe = await launch(readiness);
    check(record.probe === feature.probe, 'CLI readiness failed');
    beforeAction();
    record.output = await launch(action);
  } else {
    const port = await launch([], true);
    record.port = port;
    async function get(route, acting = false) {
      verifySources(sources);
      const response = await fetch('http://127.0.0.1:' + port + route, {
        redirect: 'error',
        signal,
      });
      const identified = response.headers.get('x-verify-token') === token;
      if (acting && identified) record.httpStatus = response.status;
      check(identified, 'HTTP identity failed');
      check(
        response.status === 200,
        acting ? 'HTTP action returned ' + response.status : 'HTTP readiness failed',
      );
      return response.text();
    }
    record.probe = await get(readiness);
    check(record.probe === feature.probe, 'Unexpected readiness response');
    beforeAction();
    record.output = await get(action, true);
  }
  verifySources(sources);
  record.observed = true;
  check(record.output === expectation, 'Unexpected output');
  verifyState(state, feature, record);
}

async function main([flag, approval, ...rest]) {
  const fileName = path.join(__dirname, 'references/feature-map.json');
  check(
    fs.realpathSync(fileName) === fileName && fs.lstatSync(fileName).isFile(),
    'Unsafe map path',
  );
  const raw = decode(fs.readFileSync(fileName));
  check(
    flag === '--approved' && !rest.length && approval === digest(raw),
    'Run approval or map mismatch',
  );
  const map = strictJSON(raw);
  check(
    path.dirname(path.dirname(path.dirname(__dirname))) === process.cwd(),
    'Wrong project root',
  );
  check(
    map.schema_version === 1 &&
      path.basename(__dirname) === 'verify-' + map.app &&
      ['.agents', '.claude'].includes(path.basename(path.dirname(path.dirname(__dirname)))) &&
      path.basename(path.dirname(__dirname)) === 'skills',
    'Wrong skill root',
  );
  const input = map.features.map(({ boot, evidence, teardown, ...feature }) => feature);
  check(isDeepStrictEqual(map, buildMap(map.app, input)), 'Source revision changed or invalid map');
  return rehearse(map);
}

async function verifyFeature(feature, sources, evidence, controller, record) {
  const { signal } = controller;
  signal.throwIfAborted();
  const timeout = setTimeout(() => controller.abort(Error('Timeout')), 5000);
  let cancel;
  try {
    const abort = new Promise((_, reject) => {
      cancel = () => reject(signal.reason);
      signal.addEventListener('abort', cancel, { once: true });
    });
    await Promise.race([runFeature(feature, sources, evidence, signal, record), abort]);
  } finally {
    clearTimeout(timeout);
    signal.removeEventListener('abort', cancel);
    for (const child of owned) {
      await stop(child);
      const info = record.processes.find((p) => p.pid === child.pid && !p.exited);
      Object.assign(info, { exited: true, code: child.exitCode, signal: child.signalCode });
    }
    // Cancellation during teardown takes precedence over an action failure.
    signal.throwIfAborted();
  }
  check(record.processes.every((p) => p.exited && p.code === 0), 'Unconfirmed clean exit');
  verifySources(sources);
  // Keep both observations if shutdown changed or removed the file.
  record.actionState = record.state;
  delete record.state;
  verifyState(statePath(evidence, feature), feature, record);
  delete record.actionState;
}

// Also used by separately approved drift checks. Keep the same private state,
// process ownership, timeout and teardown rules on both paths.
async function rehearse(map, emit = (value) => console.log(JSON.stringify(value))) {
  const controller = new AbortController();
  const cancelRun = () => controller.abort(Error('Cancelled'));
  for (const sig of ['SIGINT', 'SIGTERM']) process.on(sig, cancelRun);
  try {
    const temp = fs.realpathSync(os.tmpdir());
    check(
      temp !== process.cwd() && !temp.startsWith(process.cwd() + path.sep),
      'Choose private temporary storage outside the project',
    );
    const evidence = fs.mkdtempSync(path.join(temp, 'verify-' + map.app + '-'));
    emit({ revision: map.revision, evidence });
    for (const feature of map.features) {
      const record = { id: feature.id, processes: [] };
      try {
        await verifyFeature(feature, map.sources, evidence, controller, record);
      } finally {
        emit(record);
      }
    }
    // Later features share the private folder and must preserve earlier evidence.
    for (const f of map.features.slice(0, -1)) {
      verifyState(statePath(evidence, f), f);
    }
  } finally {
    for (const sig of ['SIGINT', 'SIGTERM']) process.off(sig, cancelRun);
  }
}
if (require.main === module)
  main(process.argv.slice(2)).catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
module.exports = { rehearse, stop, slug, buildMap, strictJSON, decode };
