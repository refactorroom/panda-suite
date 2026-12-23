'use strict';
const fs = require('node:fs'),
  path = require('node:path');
const readline = require('node:readline/promises');

function detect(root) {
  const evidence = [];
  const markers = [
    [/^go\.mod$/, 'Go, go test'],
    [/^package.json$/, 'Node'],
    [/^package-lock.json$/, 'npm'],
    [/^bun.lockb?$/, 'Bun'],
    [/^yarn.lock$/, 'Yarn'],
    [/^pnpm-lock.yaml$/, 'pnpm'],
    [/^tsconfig.*json$/, 'TypeScript'],
    [/^(pyproject.toml|requirements.*txt|uv.lock|setup.py)$/, 'Python'],
    [/\.(slnx?|csproj|fsproj)$/i, '.NET'],
    [/^Cargo.toml$/, 'Rust, cargo test'],
    [/^(Dockerfile|compose.y|docker-compose)/, 'Docker'],
    [/^(\.github\/workflows)$/, 'GitHub Actions'],
    [/^(\.claude|\.codex|\.agents|\.cursor|AGENTS.md|CLAUDE.md)$/, 'host configuration'],
    [/^\.?(eslint|vitest|jest|pytest|ruff|golangci|prettier|biome)/i, 'test/lint config'],
  ];
  function walk(dir) {
    for (const item of fs.readdirSync(dir, { withFileTypes: true })) {
      if (item.isSymbolicLink()) continue;
      const full = path.join(dir, item.name),
        rel = path.relative(root, full);
      for (const [pattern, label] of markers) {
        if (pattern.test(item.name) || pattern.test(rel)) evidence.push([rel, label]);
      }
      if (item.isFile() && ['package.json', 'pyproject.toml'].includes(item.name)) {
        const data = fs.readFileSync(full, 'utf8');
        for (const tool of [
          'jest',
          'vitest',
          'eslint',
          'biome',
          'pytest',
          'ruff',
          'mypy',
          'typescript',
          'pnpm',
          'yarn',
          'bun',
        ]) {
          if (new RegExp('\\b' + tool + '\\b', 'i').test(data)) evidence.push([rel, tool]);
        }
      }
      if (
        item.isDirectory() &&
        (!item.name.startsWith('.') || item.name === '.github') &&
        !['vendor', 'node_modules', 'target', 'dist', 'build', 'venv', 'bin', 'obj'].includes(item.name)
      )
        walk(full);
    }
  }
  walk(root);
  return evidence;
}

async function init(options) {
  const root = process.cwd();
  console.log('Detected', JSON.stringify(detect(root)));
  options.profile ??= 'core';
  if (process.stdin.isTTY && !options.yes && !options.nonInteractive && !options.dryRun) {
    const prompt = readline.createInterface({ input: process.stdin, output: process.stderr });
    try {
      if (!options.fixedProfile)
        options.profile =
          (await prompt.question('Profile core/architect/security/docs-brand/full [core]: ')).trim() ||
          'core';
      if (!options.fixedDestination)
        options.destination = path.resolve(
          (await prompt.question('Destination [' + options.destination + ']: ')).trim() ||
            options.destination,
        );
      if (!options.stub)
        options.stub = (await prompt.question('Create AGENTS.md or CLAUDE.md [none]: ')).trim();
      if (
        (await prompt.question('Install ' + options.profile + ' in ' + options.destination + '? [y/N] '))
          .trim()
          .toLowerCase() !== 'y'
      )
        return;
    } finally {
      prompt.close();
    }
  }
  if (options.stub && !['AGENTS.md', 'CLAUDE.md'].includes(options.stub)) throw Error('Invalid stub');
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
