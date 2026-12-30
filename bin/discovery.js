'use strict';
const path = require('node:path');
const { hash, readRaw, strictJSON } = require('./state');
const { failure } = require('./diagnostics');

// Bound by check_manifest_parity.py to the reviewed terms and package contract.
const indexDigest = 'e5e998f05587547f03f35597cda566718988541714e968d12de8eb73a318ee5d';

function installed(data, name) {
  if (!data.managed || data.locked || data.journal) return 'unknown';
  if (!data.managed.includes(name)) return 'missing';
  const label = data.generations[name];
  if (!label || label === 'unknown') return 'unknown';
  return label === 'current' ? 'healthy' : 'unhealthy';
}

function legacy(data, name) {
  return ['v2.3.0', 'v2.2.0', 'pre-tier'].includes(data.generations[name]);
}

function preview(command, destination) {
  // Quote the user-supplied path for a POSIX shell. Never print terminal controls.
  const quoted = /[\p{C}]/u.test(destination)
    ? '"${SKILLS_DIR:?set SKILLS_DIR}"'
    : "'" + destination.replaceAll("'", "'\\''") + "'";
  return 'panda-suite ' + command + ' --destination ' + quoted + ' --dry-run';
}

// Read the same lock as the installer. Never turn a discovery request into approval.
function remedy(result, destination, command, needed) {
  const stop = 'Preserve edits and check the project lock, exact pinned package and managed state before retrying.';
  const options = {destination, names: [], dryRun: true, quiet: true};
  try {
    const {pin} = require('./selection-lock').open(options);
    if (!pin) return preview(command, destination);
    const fresh = result.diagnostics.some(d => d.code === 'NO_STATE');
    const expand = !needed.every(name => Object.hasOwn(pin.skills, name));
    if (fresh && expand) return 'Install the original pinned selection before reviewing a selector change.';
    options.command = fresh ? 'install' : 'update';
    if (expand) Object.assign(options, {repin: true, profile: 'full'});
    // Validate layout, prior archive, unmanaged collisions and actual selector.
    require('./operations').run(options);
    if (!expand) return preview(options.command, destination);
    return 'Review expansion to all skills and the replacement team lock before approval. ' +
      preview('update --repin --profile full', destination);
  } catch {
    return stop;
  }
}

function suggest(goal, contract, result, destination) {
  let terms;
  try {
    const raw = readRaw(path.join(__dirname, 'capabilities.json'));
    if (hash(raw) !== indexDigest) throw Error();
    const index = strictJSON(raw);
    if (index.contract !== hash(readRaw(path.join(__dirname, 'skill-contract.json'))))
      throw Error();
    terms = index.terms;
  } catch {
    return failure('invalid', 'CAPABILITIES', 'Rebuild the offline capability index.');
  }
  // Match literal reviewed phrases only. Never relay the goal to a worker or prompt.
  const text = goal.normalize('NFC').toLowerCase().replace(/\s+/g, ' ');
  const words = ' ' + text.replace(/[^a-z0-9]+/g, ' ') + ' ';
  const candidates = [];
  for (const [name, phrases] of Object.entries(terms)) {
    const match = phrases.find((p) =>
      /[ก-๙]/.test(p) ? text.includes(p) : words.includes(' ' + p + ' '),
    );
    if (!match) continue;
    const health = installed(result.data, name);
    const item = {
      name,
      reason: 'Matched ' + match,
      health,
      mode: contract.catalog[name].mode,
      example: '$' + name + ' <task>',
    };
    if (health === 'missing' || result.diagnostics.some((d) => d.code === 'NO_STATE'))
      item.remedy = remedy(result, destination, 'install --skill ' + name, [name]);
    else if (health === 'unhealthy' && legacy(result.data, name))
      item.remedy = remedy(result, destination, 'update', [name]);
    if (name === 'panda-lead') {
      candidates.splice(0, candidates.length, item);
      break;
    }
    candidates.push(item);
  }
  const diagnostics = result.diagnostics.filter((d) => d.code !== 'NO_STATE');
  return {
    status: diagnostics.length ? result.status : 'ok',
    data: { candidates },
    diagnostics,
  };
}

// Full workflow in Lead and Craft references/adlc.md. A condition is never
// inferred from package membership, even when every alternative is installed.
const phases = [
  ['Intake', ['lead']],
  ['Gate 1 · specification', ['brainstorm', 'requirements', 'impact', 'spec']],
  ['Gate 2 · plan and baseline', ['plan', 'git']],
  ['Implementation', ['test', 'execute']],
  [
    'Quality',
    ['craft', 'review'],
    [
      ['Security boundaries', ['security']],
      ['Hot paths', ['perf']],
      ['Skills or prompts', ['skill-lab', 'invaris', 'evaris']],
      ['User-visible changes · rendered UI', ['design']],
      ['User-visible changes · accessibility', ['test']],
    ],
  ],
  [
    'Documentation and release',
    ['release'],
    [
      ['Technical documentation', ['write']],
      ['User journeys', ['manual']],
    ],
  ],
  ['Git handoff and retrospective', ['git', 'lead']],
];

function lifecycle(result, destination) {
  const { data, diagnostics } = result;
  const entries = (ids) =>
    ids.map((id) => {
      const name = 'panda-' + id;
      return { name, health: installed(data, name) };
    });
  const gates = phases.map(([title, ids, conditions = []], phase) => {
    const required = entries(ids);
    const blocked = required.some((item) => item.health !== 'healthy');
    const conditional = conditions.map(([trigger, choices]) => ({
      trigger,
      status: 'pending',
      anyOf: entries(choices),
    }));
    return { phase, title, required, blocked, conditional };
  });
  if (gates.some((g) => g.blocked)) {
    diagnostics.push({
      code: 'ADLC_BLOCKED',
      severity: 'error',
      message: 'Required skills are missing, unhealthy or unknown.',
    });
    if (result.status === 'ok') result.status = 'invalid';
  }
  const adlc = { gates, notice: 'Membership only. No approval granted.' };
  if (result.status !== 'ok') {
    const steps = [];
    const required = gates.flatMap((g) => g.required);
    if (
      diagnostics.some((d) => d.code !== 'ADLC_BLOCKED') ||
      required.some((item) => data.generations[item.name] === 'unversioned')
    )
      steps.push('Preserve edits and verify state, version and local files before making changes.');
    if (required.some((item) => item.health === 'unhealthy' && legacy(data, item.name)))
      steps.push('Preview refresh of managed skills: ' + remedy(result, destination, 'update', []));
    if (
      required.some((item) => item.health === 'missing') ||
      diagnostics.some((d) => d.code === 'NO_STATE')
    )
      steps.push('Preview additions: ' + remedy(result, destination, 'install --profile full', required.map(item => item.name)));
    adlc.remedy = steps.join('\n');
  }
  return { status: result.status, data: adlc, diagnostics };
}

function render({ data, diagnostics }) {
  const lines = diagnostics.map((d) => d.code + ': ' + d.message);
  if (data.candidates) {
    if (!data.candidates.length) lines.push('No match.');
    for (const c of data.candidates) {
      lines.push([c.name, c.reason, c.health, c.mode, c.example].join(' · '));
      if (c.remedy) lines.push(c.remedy);
    }
  }
  if (data.gates) {
    const list = (items) => items.map((i) => i.name + ' (' + i.health + ')').join(', ');
    for (const g of data.gates) {
      lines.push(
        'Phase ' +
          g.phase +
          ' ' +
          g.title +
          (g.blocked ? ' [blocked]' : '') +
          ': ' +
          list(g.required),
      );
      for (const c of g.conditional)
        lines.push(
          '  ' +
            c.status +
            ' · ' +
            c.trigger +
            (c.anyOf.length > 1 ? ' (any one)' : '') +
            ': ' +
            list(c.anyOf),
        );
    }
    lines.push(data.notice);
    if (data.remedy) lines.push(data.remedy);
  }
  return lines.join('\n');
}
module.exports = { suggest, lifecycle, render };
