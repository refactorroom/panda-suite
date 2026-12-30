'use strict';
const fs = require('node:fs'),
  path = require('node:path');
const readline = require('node:readline/promises');
const config = require('./project-config');

function managerLabel(name) {
  return name === 'bun' ? 'Bun' : name === 'yarn' ? 'Yarn' : name;
}

function detect(root, evidence = config.packageEvidence(root)) {
  const observations = [],
    warnings = [],
    patterns = [];
  const markers = [
    [/^go\.mod$/, 'Go, go test'],
    [/^package\.json$/, 'Node'],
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
      const manager = config.lockManagers.get(item.name);
      if (manager && fs.lstatSync(file, { throwIfNoEntry: false })?.nlink === 1)
        add(managerLabel(manager), 'filename');
      for (const [pattern, label] of markers) if (pattern.test(item.name)) add(label, 'filename');
      if (!['package.json', 'pyproject.toml'].includes(item.name)) continue;
      try {
        if (fs.statSync(file).size > 1048576) throw Error();
        if (item.name === 'pyproject.toml') {
          const text = fs.readFileSync(file, 'utf8');
          if (!/^\s*\[[\w.-]+\]/m.test(text)) throw Error();
          for (const match of text.matchAll(/^\s*\[tool\.(pytest|ruff|mypy)(?:\.[\w.-]+)?\]\s*$/gm))
            add(match[1], 'tool table');
          continue;
        }
        const data = dir === root ? evidence.manifest : JSON.parse(fs.readFileSync(file, 'utf8'));
        if (dir === root && evidence.declared) add(managerLabel(evidence.declared), 'packageManager');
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

function projectHook(root, options) {
  const { exists } = require('./inventory');
  const { stateName } = require('./state');
  const dir = path.join(root, '.codex');
  const file = path.join(dir, 'hooks.json');
  const script = path.join(dir, 'panda-quoted.cjs');
  if (options.noCodexHook || options.destination !== path.join(root, '.agents', 'skills') ||
      exists(path.join(options.destination, stateName))) return null;

  // A new CODEX_HOME can be below a symlinked parent, e.g. /var on macOS.
  function canonical(input) {
    const p = path.resolve(input);
    if (exists(p)) return fs.realpathSync(p);
    return path.join(canonical(path.dirname(p)), path.basename(p));
  }
  const home = require('node:os').homedir();
  const codex = canonical(process.env.CODEX_HOME || path.join(home, '.codex'));
  if (process.platform === 'win32' || root === canonical(home) ||
      (exists(dir) && !fs.lstatSync(dir).isDirectory()) ||
      root === codex || dir === codex || exists(file) || exists(script)) {
    console.warn('Codex hook skipped. Check home, platform and existing project files:', file);
    return null;
  }
  console.log('Create project Codex hook after installation:', file, script);
  const { hash } = require('./state');
  const { directory } = require('./inventory');
  const source = require.resolve('./codex-quoted');
  const bytes = fs.readFileSync(source);
  const config = require('./codex-quoted').config(script);
  const json = JSON.stringify(config, null, 2) + '\n';
  const effect = {
    executable: process.execPath,
    command: config.hooks.UserPromptSubmit[0].hooks[0].command,
    script: { path: script, before: null, sha256: hash(bytes) },
    config: { path: file, before: null, sha256: hash(json) },
  };
  function verify(target, expected) {
    directory(dir);
    if (!fs.lstatSync(target).isFile() || hash(fs.readFileSync(target)) !== expected)
      throw Error('Project hook changed: ' + target);
  }
  function pending() {
    if (exists(dir)) directory(dir);
    if (exists(script) || exists(file) || hash(fs.readFileSync(source)) !== effect.script.sha256)
      throw Error('Project hook changed. Preview again.');
  }
  function current() {
    verify(script, effect.script.sha256);
    verify(file, effect.config.sha256);
  }
  function apply() {
    let status = 'script and config pending';
    try {
      pending();
      if (!exists(dir)) fs.mkdirSync(dir);
      directory(dir);
      fs.writeFileSync(script, bytes, {flag: 'wx'});
      status = 'script created, config pending';
      verify(script, effect.script.sha256);
      fs.writeFileSync(file, json, {flag: 'wx'});
      status = 'script and config created';
      current();
      console.log('Review and trust the project hook in Codex before relying on it.');
    } catch (error) {
      throw Error('Skills installed. Check project hook files (' + status + '): ' + error.message);
    }
  }
  return {effect, pending, current, apply};
}

async function init(options) {
  const root = process.cwd();
  const evidence = config.packageEvidence(root);
  const report = detect(root, evidence);
  console.log('Detected', JSON.stringify(report));
  const signals = [
    ...new Set(
      report.observations
        .filter((x) => x.origin !== 'incidental' && !x.unverified)
        .map((x) => x.signal),
    ),
  ];
  if (signals.length) console.log('Suggested core for project checks:', signals.join(', '));
  const ops = require('./operations');
  const input = options.projectConfig ? config.load(root, evidence) : null;
  const interactive =
    process.stdin.isTTY &&
    !options.yes &&
    !options.nonInteractive &&
    !options.dryRun &&
    !options['approve-config'];
  const prompt = interactive
    ? readline.createInterface({ input: process.stdin, output: process.stderr })
    : null;
  const answers = {};
  let proposal, installHook, file, present;
  try {
    if (prompt) {
      const defaults = input
        ? config.propose(root, input, options).view.after
        : { profile: 'core' };
      if (!options.fixedProfile) {
        const answer = (
          await prompt.question(
            'Profile core/architect/security/docs-brand/full [' + defaults.profile + ']: ',
          )
        ).trim();
        if (answer) answers.profile = answer;
      }
      if (!options.fixedDestination)
        options.destination = path.resolve(
          (await prompt.question('Destination [' + options.destination + ']: ')).trim() ||
            options.destination,
        );
      if (!options.stub)
        options.stub = (await prompt.question('Create AGENTS.md or CLAUDE.md [none]: ')).trim();
      if (input) {
        for (const key of config.fields) {
          if (options[key] !== undefined) continue;
          const value = defaults.commands?.[key] ?? defaults[key.replaceAll('-', '_')];
          const answer = (
            await prompt.question(key + ' [' + (config.display(value) ?? 'unknown') + ']: ')
          ).trim();
          if (answer) answers[key] = answer;
        }
      }
    }
    if (options.stub && !['AGENTS.md', 'CLAUDE.md'].includes(options.stub))
      throw Error('Invalid stub');
    if (input) {
      if (config.projectRoot(options.destination) !== root)
        throw Error('Select a project-local destination.');
      proposal = config.propose(root, input, options, answers);
      config.checkLayout(root, options, proposal.view.after);
      options.profile = proposal.view.after.profile;
    } else options.profile ??= answers.profile || 'core';
    console.log(
      'Profile',
      options.profile,
      proposal?.view.sources.profile ??
        (options.fixedProfile
          ? 'explicit'
          : options.profile === 'core'
            ? 'default'
            : 'interactive'),
    );
    options.selection = require('./selection-lock').open(options);
    file = options.stub && path.join(root, options.stub);
    present = file && fs.lstatSync(file, { throwIfNoEntry: false });
    if (proposal && present && !present.isFile()) throw Error('Unsafe instruction stub');
    if (file) console.log(present ? 'Preserve' : 'Create', file);
    installHook = projectHook(root, options);
    if (proposal) {
      const plan = ops.run({ ...options, dryRun: true });
      const effects = {
        destination: options.destination,
        plan,
        stub: file || null,
        createStub: !!file && !present,
        hook: installHook?.effect ?? null,
      };
      const digest = config.preview(root, proposal, effects);
      if (options.dryRun) return;
      if (!prompt && options['approve-config'] !== digest)
        throw Error('Preview with --dry-run and pass the reviewed --approve-config digest.');
      options.approvedPlan = JSON.stringify(plan);
    }
    if (
      prompt &&
      (
        await prompt.question(
          'Install ' +
            options.profile +
            ' in ' +
            options.destination +
            (proposal ? ' and apply this project diff' : '') +
            '? [y/N] ',
        )
      )
        .trim()
        .toLowerCase() !== 'y'
    )
      return;
  } finally {
    prompt?.close();
  }
  if (proposal) config.current(root, proposal);
  installHook?.pending();
  ops.run(options);
  if (options.dryRun) return;
  let hookStatus = installHook ? 'pending' : 'unchanged';
  let stubStatus = file && !present ? 'pending' : 'unchanged';
  try {
    if (proposal) config.current(root, proposal);
    installHook?.apply();
    if (installHook) hookStatus = 'created';
    if (file && !present) {
      try {
        fs.writeFileSync(
          file,
          '# Project instructions\n\nCheck local conventions and tests before changing code.\n',
          { flag: 'wx' },
        );
      } catch (e) {
        throw Error('Skills installed. Stub creation failed: ' + e.message);
      }
      stubStatus = 'created';
    }
    if (proposal) {
      config.publish(root, proposal, installHook?.current);
      console.log('Project config applied:', proposal.view.action);
    }
  } catch (error) {
    if (!proposal) throw error;
    throw Error(
      'Managed installation complete. Project config incomplete. Check hook and stub files, preserve edits and preview again. ' +
        `Hook ${hookStatus}, stub ${stubStatus}. ` +
        error.message,
    );
  }
}
module.exports = { detect, init };
