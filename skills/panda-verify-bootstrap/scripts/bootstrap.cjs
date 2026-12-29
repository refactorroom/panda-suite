'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { homedir } = require('node:os');
const { isDeepStrictEqual } = require('node:util');

const digest = (data) => createHash('sha256').update(data).digest('hex');
const { slug, buildMap, strictJSON, decode } = require('./run.cjs');
const check = (ok, message) => {
  if (!ok) throw Error(message);
};
const stat = (file) => fs.lstatSync(file, { throwIfNoEntry: false });

function inspect(root) {
  const files = [];
  let budget = 4000;
  let truncated = false;
  function visit(folder, depth) {
    for (const item of fs.readdirSync(folder, { withFileTypes: true })) {
      if (--budget < 0) {
        truncated = true;
        break;
      }
      if (
        item.name.startsWith('.') ||
        ['node_modules', 'dist', 'vendor', 'build'].includes(item.name)
      )
        continue;
      const file = path.join(folder, item.name);
      if (item.isDirectory()) {
        if (depth < 5) visit(file, depth + 1);
        else truncated = true;
        continue;
      }
      if (!item.isFile()) continue;
      const name = path.relative(root, file).split(path.sep).join('/');
      if (
        !/(^|\/)(package\.json|Dockerfile[^/]*|(?:docker-)?compose\.ya?ml|Makefile|go\.mod|Cargo\.toml|pyproject\.toml|[^/]+\.(?:sql|[cm]?js|[jt]sx?|py|go|rs|html))$/i.test(
          name,
        )
      )
        continue;
      const row = { path: name };
      if (item.name === 'package.json' && stat(file).size <= 1048576) {
        const pkg = JSON.parse(fs.readFileSync(file, 'utf8'));
        row.scripts = Object.keys(pkg.scripts || {});
        row.entry = pkg.main || null;
        row.bin = pkg.bin || null;
      }
      if (/\.(?:[cm]?js|[jt]sx?|html)$/.test(name) && stat(file).size <= 1048576) {
        // Advisory literal hints only. Dynamic routes need manual review.
        const code = fs.readFileSync(file, 'utf8');
        const hints = code.matchAll(
          /(?:\.get\(|\.post\(|\.url\s*===|path=|href=)\s*['"](\/[\w/-]*)['"]/g,
        );
        row.routes = [...new Set(Array.from(hints, (m) => m[1]))].slice(0, 50);
        row.cli = code.includes('process.argv');
      }
      files.push(row);
    }
  }
  visit(root, 0);
  return { files: files.sort((a, b) => a.path.localeCompare(b.path)), truncated };
}

function plan(root, app, folder, input, resume) {
  check(slug.test(app) && app.length <= 48, 'Invalid app slug');
  check(['.agents/skills', '.claude/skills'].includes(folder), 'Choose a project skill root');
  check(root !== path.dirname(root) && root !== fs.realpathSync(homedir()), 'Unsafe project root');
  for (const part of [folder.split('/')[0], folder])
    check(!stat(part) || stat(part).isDirectory(), 'Unsafe skill root');
  const target = folder + '/verify-' + app;
  check(
    resume ? stat(target)?.isDirectory() : !stat(target),
    'Check existing verifier. Preserve edits.',
  );
  const inventory = inspect(root);
  const map = JSON.stringify(buildMap(app, input, inventory), null, 2) + '\n';
  const runner = fs.readFileSync(path.join(__dirname, 'run.cjs'), 'utf8');
  const guide = renderGuide(app, target, map);
  const files = { 'SKILL.md': guide, 'references/feature-map.json': map, 'run.cjs': runner };
  return { target, files, digest: digest(JSON.stringify([root, target, files])) };
}

function renderGuide(app, target, map) {
  return [
    '---',
    'name: verify-' + app,
    'description: Explicitly rehearse reviewed local features for ' + app + '.',
    'disable-model-invocation: true',
    '---',
    '',
    '# Verify ' + app,
    '',
    'From the project root, review references/feature-map.json and run.cjs as data.',
    'Confirm the source revision, preconditions and permission to execute every step.',
    'Use only trusted, isolated entries. Never use real data or an existing service.',
    'For CLI features probe then invoke the entry using the listed argument arrays.',
    'For HTTP start the listed entry, check readiness then GET the action on its private listener.',
    'Compare exact output and state. Stop on mismatch. Retain private evidence and confirm teardown.',
    'Run this sequence with Node 20+ only after separate approval:',
    '',
    '    node ' + target + '/run.cjs --approved ' + digest(map),
    '',
  ].join('\n');
}

function readGuide(root, folder, app) {
  check(
    ['.agents/skills', '.claude/skills'].includes(folder) &&
      typeof app === 'string' &&
      slug.test(app) &&
      app.length <= 48,
    'Invalid verifier path',
  );
  const target = folder + '/verify-' + app;
  function read(name) {
    const file = path.join(root, target, name);
    check(fs.realpathSync(file) === file && stat(file).isFile(), 'Unsafe verifier file');
    return decode(fs.readFileSync(file));
  }
  const guide = read('SKILL.md');
  const raw = read('references/feature-map.json');
  const map = strictJSON(raw);
  const input = map.features.map(({ boot, evidence, teardown, ...feature }) => feature);
  const current = buildMap(app, input, undefined, root);
  // The manifest was optional at generation time and can be added or removed.
  const sources = [...new Set(input.map((f) => f.entry))];
  if (Object.hasOwn(map.sources, 'package.json')) sources.push('package.json');
  check(
    isDeepStrictEqual(map, { ...current, sources: map.sources, revision: map.revision }) &&
      isDeepStrictEqual(Object.keys(map.sources), sources) &&
      Object.values(map.sources).every((h) => typeof h === 'string' && /^[a-f0-9]{64}$/.test(h)) &&
      map.revision === digest(JSON.stringify(map.sources)),
    'Invalid feature map',
  );
  const runner = read('run.cjs');
  // Recognize prior copies as stale data. Drift always uses the installed runner.
  const previous = [
    '3bff8a80095d3ff7fe6e01666dda558d617cdcf5db145a461eca02bf3780d6fc',
    '177274e16dba71ae5a4df8a37f100346b71ae9ba8a3a3e7237579f6905d1564f',
  ].includes(digest(runner));
  check(
    previous || runner === fs.readFileSync(path.join(__dirname, 'run.cjs'), 'utf8'),
    'Unknown verifier runner',
  );
  check(guide === renderGuide(app, target, raw), 'Invalid or edited verifier guide');
  return {
    map,
    current,
    mapDigest: digest(raw),
    preimage: digest(JSON.stringify([guide, raw, runner])),
    previous,
  };
}

function main([mode, app, folder = '.agents/skills', approval, ...extra]) {
  const root = process.cwd();
  if (mode === 'inspect') return inspect(root);
  check(
    ['preview', 'apply', 'resume'].includes(mode) && app && !extra.length,
    'Expected preview, apply or resume',
  );
  const input = strictJSON(decode(fs.readFileSync(0)));
  const resume = mode === 'resume';
  const proposal = plan(root, app, folder, input, resume);
  if (mode === 'preview') return proposal;
  check(approval === proposal.digest, 'Review the current preview before writing');
  const { target, files } = proposal;
  const refs = target + '/references';
  const pending = target + '/.guide.pending';
  const effects = [];
  const steps = [
    [refs + '/feature-map.json', files['references/feature-map.json']],
    [target + '/run.cjs', files['run.cjs']],
    [pending, files['SKILL.md']],
  ];
  function matches(file, data) {
    check(
      stat(file)?.isFile() && fs.readFileSync(file).equals(Buffer.from(data)),
      'Preserve changed file ' + file,
    );
  }
  function mkdir(dir) {
    fs.mkdirSync(dir, { mode: 0o700 });
    effects.push({ path: dir, status: 'created' });
  }
  try {
    for (const dir of [folder.split('/')[0], folder]) {
      if (!stat(dir)) mkdir(dir);
      check(stat(dir).isDirectory(), 'Unsafe directory');
    }
    check(isDeepStrictEqual(proposal, plan(root, app, folder, input, resume)), 'Inputs changed');
    if (!resume) mkdir(target);
    else {
      // Never fill gaps until all existing paths match the reviewed proposal.
      check(
        fs
          .readdirSync(target)
          .every((n) => ['references', 'run.cjs', '.guide.pending'].includes(n)),
        'Unexpected files or published guide',
      );
      if (stat(refs))
        check(
          stat(refs).isDirectory() && fs.readdirSync(refs).every((n) => n === 'feature-map.json'),
          'Unexpected references',
        );
      for (const [file, data] of steps) if (stat(file)) matches(file, data);
    }
    if (!stat(refs)) mkdir(refs);
    for (const [file, data] of steps) {
      if (resume && stat(file)) {
        matches(file, data);
        effects.push({ path: file, status: 'matched' });
        continue;
      }
      const fd = fs.openSync(file, 'wx', 0o600);
      const effect = { path: file, status: 'incomplete' };
      effects.push(effect);
      try {
        fs.writeFileSync(fd, data);
      } finally {
        fs.closeSync(fd);
      }
      effect.status = 'created';
    }
    for (const [file, data] of steps) matches(file, data);
    // Publish the complete guide exclusively, never a partially written SKILL.md.
    const guide = target + '/SKILL.md';
    fs.linkSync(pending, guide);
    effects.push({ path: guide, status: 'published' });
    fs.unlinkSync(pending);
    effects.push({ path: pending, status: 'removed' });
    return { created: target, digest: approval, effects };
  } catch (error) {
    console.error(JSON.stringify({ target, effects }));
    throw error;
  }
}
module.exports = { readGuide };
if (require.main === module)
  try {
    console.log(JSON.stringify(main(process.argv.slice(2))));
  } catch (error) {
    console.error(error instanceof SyntaxError ? 'Invalid input JSON' : error.message);
    process.exitCode = 1;
  }
