'use strict';
const fs = require('node:fs'),
  path = require('node:path');
const readline = require('node:readline/promises');

function detect(root) {
  const observations = [],
    warnings = [],
    patterns = [];
  const markers = [
    [/^go\.mod$/, 'Go, go test'],
    [/^package\.json$/, 'Node'],
    [/^package-lock\.json$/, 'npm'],
    [/^bun\.lockb?$/, 'Bun'],
    [/^yarn\.lock$/, 'Yarn'],
    [/^pnpm-lock\.yaml$/, 'pnpm'],
    [/^tsconfig.*\.json$/, 'TypeScript'],
    [/^(pyproject\.toml|requirements.*\.txt|uv\.lock|setup\.py)$/, 'Python'],
    [/\.(slnx?|csproj|fsproj)$/i, '.NET'],
    [/^Cargo\.toml$/, 'Rust, cargo test'],
    [/^(Dockerfile(?:\..+)?|(?:docker-)?compose\.ya?ml)$/, 'Docker'],
    [/^(\.github\/workflows)$/, 'GitHub Actions'],
    [/^(\.claude|\.codex|\.agents|\.cursor|AGENTS\.md|CLAUDE\.md)$/, 'host configuration'],
    [
      /^\.?(eslint|vitest|jest|pytest|ruff|golangci|prettier|biome)(?:rc)?(?:\.config)?(?:\.\w+)?$/i,
      'test/lint config',
    ],
  ];
  function walk(dir) {
    let items;
    try {
      items = fs.readdirSync(dir, { withFileTypes: true });
    } catch {
      warnings.push({ path: path.relative(root, dir) || '.', reason: 'Unreadable directory' });
      return;
    }
    for (const item of items) {
      if (item.isSymbolicLink()) continue;
      const file = path.join(dir, item.name),
        rel = path.relative(root, file).split(path.sep).join('/');
      const add = (signal, reason) => observations.push({ path: rel, signal, reason });
      if (item.isDirectory()) {
        if (['.claude', '.agents', '.codex', '.cursor'].includes(item.name))
          add('host configuration', 'host directory');
        if (rel === '.github/workflows') add('GitHub Actions', 'workflow directory');
        if (
          (!item.name.startsWith('.') || item.name === '.github') &&
          ![
            'vendor',
            'node_modules',
            'target',
            'dist',
            'build',
            'venv',
            'bin',
            'obj',
            '__pycache__',
            'coverage',
          ].includes(item.name)
        )
          walk(file);
        continue;
      }
      if (!item.isFile()) continue;
      for (const [pattern, label] of markers) if (pattern.test(item.name)) add(label, 'filename');
      if (!['package.json', 'pyproject.toml'].includes(item.name)) continue;
      try {
        if (fs.statSync(file).size > 1048576) throw Error();
        const text = fs.readFileSync(file, 'utf8');
        if (item.name === 'pyproject.toml') {
          if (!/^\s*\[[\w.-]+\]/m.test(text)) throw Error();
          for (const match of text.matchAll(/^\s*\[tool\.(pytest|ruff|mypy)(?:\.[\w.-]+)?\]\s*$/gm))
            add(match[1], 'tool table');
          continue;
        }
        const data = JSON.parse(text);
        if (!data || Array.isArray(data) || typeof data !== 'object') throw Error();
        if (dir === root && Object.hasOwn(data, 'workspaces')) {
          const list = Array.isArray(data.workspaces) ? data.workspaces : data.workspaces?.packages;
          if (!Array.isArray(list)) throw Error();
          for (const raw of list) {
            const parts =
              typeof raw === 'string' ? raw.replace(/^\.\//, '').replace(/\/$/, '').split('/') : [];
            if (
              !parts.length ||
              parts.some((x) => x !== '*' && (!/^[\w@.-]+$/.test(x) || x === '.' || x === '..'))
            ) {
              warnings.push({ path: rel, reason: 'Unsupported workspace pattern' });
            } else patterns.push(parts);
          }
        }
        for (const key of ['dependencies', 'devDependencies', 'peerDependencies']) {
          for (const name of Object.keys(data[key] ?? {}))
            if (
              [
                'jest',
                'vitest',
                'eslint',
                'biome',
                'typescript',
                'pnpm',
                'yarn',
                'bun',
                '@biomejs/biome',
              ].includes(name)
            )
              add(name, key);
        }
      } catch {
        for (const row of observations) if (row.path === rel) row.unverified = true;
        warnings.push({ path: rel, reason: 'Unreadable or unsupported manifest' });
      }
    }
  }
  walk(root);
  for (const row of observations) {
    const parts = row.path.split('/').slice(0, -1);
    row.origin =
      !parts.length || row.path === '.github/workflows'
        ? 'root'
        : patterns.some(
              (p) => p.length === parts.length && p.every((x, i) => x === '*' || x === parts[i]),
            )
          ? 'workspace'
          : 'incidental';
  }
  const byPath = (a, b) =>
    a.path.localeCompare(b.path) || String(a.signal).localeCompare(String(b.signal));
  return { observations: observations.sort(byPath), warnings: warnings.sort(byPath) };
}

async function init(options) {
  const root = process.cwd();
  const report = detect(root);
  console.log('Detected', JSON.stringify(report));
  const signals = [
    ...new Set(
      report.observations
        .filter((x) => x.origin !== 'incidental' && !x.unverified)
        .map((x) => x.signal),
    ),
  ];
  if (signals.length) console.log('Suggested core for project checks:', signals.join(', '));
  options.profile ??= 'core';
  if (process.stdin.isTTY && !options.yes && !options.nonInteractive && !options.dryRun) {
    const prompt = readline.createInterface({ input: process.stdin, output: process.stderr });
    try {
      if (!options.fixedProfile)
        options.profile =
          (
            await prompt.question('Profile core/architect/security/docs-brand/full [core]: ')
          ).trim() || 'core';
      if (!options.fixedDestination)
        options.destination = path.resolve(
          (await prompt.question('Destination [' + options.destination + ']: ')).trim() ||
            options.destination,
        );
      if (!options.stub)
        options.stub = (await prompt.question('Create AGENTS.md or CLAUDE.md [none]: ')).trim();
      if (
        (
          await prompt.question(
            'Install ' + options.profile + ' in ' + options.destination + '? [y/N] ',
          )
        )
          .trim()
          .toLowerCase() !== 'y'
      )
        return;
    } finally {
      prompt.close();
    }
  }
  if (options.stub && !['AGENTS.md', 'CLAUDE.md'].includes(options.stub))
    throw Error('Invalid stub');
  console.log(
    'Profile',
    options.profile,
    options.fixedProfile ? 'explicit' : options.profile === 'core' ? 'default' : 'interactive',
  );
  const file = options.stub && path.join(root, options.stub);
  const present = file && fs.lstatSync(file, { throwIfNoEntry: false });
  if (file) console.log(present ? 'Preserve' : 'Create', file);
  require('./operations').run(options);
  if (file && !present && !options.dryRun) {
    try {
      fs.writeFileSync(
        file,
        '# Project instructions\n\nCheck local conventions and tests before changing code.\n',
        { flag: 'wx' },
      );
    } catch (e) {
      throw Error('Skills installed. Stub creation failed: ' + e.message);
    }
  }
}
module.exports = { detect, init };
