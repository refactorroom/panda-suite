'use strict';
const { createHash } = require('node:crypto');
const { readGuide } = require('./bootstrap.cjs');
const { rehearse } = require('./run.cjs');
const digest = (value) => createHash('sha256').update(JSON.stringify(value)).digest('hex');

function plan([app, folder, id, ...change]) {
  const expected = change[0] === '--promise' ? change.splice(0, 2) : null;
  const root = process.cwd();
  const { map, current, preimage, previous } = readGuide(root, folder, app);
  const original = current.features.find((f) => f.id === id);
  if (!original) throw Error('Unknown feature');
  let promised = original;
  if (change.length) {
    const [flag, from, to] = change;
    if (
      change.length !== 3 ||
      flag !== '--rename' ||
      original.action !== from ||
      from === to ||
      !/^\/(?!\/)[a-zA-Z0-9_/-]*$/.test(to)
    )
      throw Error('Expected a reviewed HTTP rename');
    promised = { ...original, action: to };
  }
  const changed = [
    ...new Set([...Object.keys(map.sources), ...Object.keys(current.sources)]),
  ].filter((file) => current.sources[file] !== map.sources[file]);
  const preview = {
    app,
    id,
    preimage,
    previous,
    changed,
    before: map.revision,
    revision: current.revision,
    original: original.action,
    action: promised.action,
    promise: digest([app, promised]),
  };
  if (expected && expected[1] !== preview.promise) throw Error('Feature promise changed');
  return {
    preview: { ...preview, digest: digest([root, folder, preview]) },
    current,
    original,
    promised,
  };
}

// An exit code alone is ambiguous. Only a response from the identified
// action or a completed command can contradict the feature promise.
async function observe(current, feature) {
  const evidence = [];
  try {
    await rehearse({ ...current, features: [feature] }, (event) => evidence.push(event));
    return { status: 'pass', evidence };
  } catch (error) {
    const record = evidence[1];
    const clean =
      record?.processes.length && record.processes.every((p) => p.exited && p.code === 0);
    const failed = record?.observed || (record?.httpStatus && record.httpStatus !== 200);
    const status =
      clean && failed && !['Cancelled', 'Timeout', 'Source revision changed'].includes(error.message)
        ? 'failed'
        : 'inconclusive';
    return { status, evidence, failure: error.message };
  }
}

async function main([mode, ...args]) {
  const approval = mode === 'replay' ? args.shift() : undefined;
  const { preview, current, original, promised } = plan(args);
  if (mode === 'preview') return preview;
  if (mode !== 'replay' || approval !== preview.digest)
    throw Error('Review current replay preview');
  const first = await observe(current, original);
  const report = { ...preview, first };
  const renamed = original !== promised;
  function unchanged() {
    try {
      return plan(args).preview.digest === approval;
    } catch {
      return false;
    }
  }
  if (renamed && first.status !== 'inconclusive' && unchanged())
    report.successor = await observe(current, promised);
  const valid = unchanged() && (!renamed || report.successor);
  const status = valid ? (report.successor || first).status : 'inconclusive';
  report.issues = [];
  if (renamed || preview.previous) report.issues.push('stale-guidance');
  if (status !== 'pass') report.issues.push(status === 'failed' ? 'regression' : status);
  process.exitCode = status === 'inconclusive' ? 2 : report.issues.length ? 1 : 0;
  return report;
}
main(process.argv.slice(2)).then(
  (result) => console.log(JSON.stringify(result)),
  (error) => {
    console.error(error.message);
    process.exitCode = 2;
  },
);
