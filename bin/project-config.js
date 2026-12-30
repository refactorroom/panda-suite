'use strict';

const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { isDeepStrictEqual } = require('node:util');
const { hash, strictJSON } = require('./state');
const { resolveProfile } = require('./profiles');
const { exists, directory } = require('./inventory');

const fields = ['issue-tracker', 'build', 'test', 'verify', 'glossary-path', 'adr-dir', 'roles'];
const commands = ['build', 'test', 'verify'];
const roleNames = ['investigation', 'bug_fix', 'feature', 'refactor', 'review', 'mechanical_sweep'];
const budgets = ['small', 'medium', 'large', 'unlimited'];
const relative = '.panda/config.json';

function check(valid) {
  if (!valid) throw Error('Invalid project settings. Check schema, roles and local paths.');
}
function object(value, keys) {
  check(value && typeof value === 'object' && !Array.isArray(value));
  if (keys) check(Object.keys(value).every((k) => keys.includes(k)));
}
function text(value) {
  check(typeof value === 'string' && value.trim() && !/[\p{C}\p{Zl}\p{Zp}]/u.test(value));
}
function validateRoles(roles) {
  object(roles, roleNames);
  for (const row of Object.values(roles)) {
    object(row, ['reasoning', 'model']);
    check(budgets.includes(row.reasoning));
    if (Object.hasOwn(row, 'model')) text(row.model);
  }
}

// Never follow a project path through a link, including a dangling leaf.
function local(root, name, folder = false) {
  text(name);
  check(!/[\\:]/.test(name));
  const parts = name.split('/');
  let file = root;
  for (const [i, part] of parts.entries()) {
    check(!['', '.', '..', '.git'].includes(part.toLowerCase()));
    file = path.join(file, part);
    if (exists(file)) {
      const stat = fs.lstatSync(file);
      check(
        !stat.isSymbolicLink() &&
          (folder || i < parts.length - 1 ? stat.isDirectory() : stat.isFile()),
      );
    }
  }
  return file;
}

function read(root) {
  const file = local(root, relative);
  if (!exists(file)) return null;
  const stat = fs.lstatSync(file);
  check(stat.size <= 1048576 && stat.nlink === 1);
  const bytes = fs.readFileSync(file);
  const raw = bytes.toString('utf8');
  check(Buffer.from(raw).equals(bytes));
  return raw;
}

function validate(root, config) {
  object(config, [
    'schema_version',
    'profile',
    'issue_tracker',
    'commands',
    'glossary_path',
    'adr_dir',
    'roles',
  ]);
  check(
    config.schema_version === 1 &&
      typeof config.profile === 'string' &&
      Object.hasOwn(require('../profiles.json').profiles, config.profile),
  );
  if (Object.hasOwn(config, 'issue_tracker')) text(config.issue_tracker);
  if (Object.hasOwn(config, 'commands')) {
    object(config.commands, commands);
    for (const v of Object.values(config.commands)) text(v);
  }
  if (Object.hasOwn(config, 'glossary_path')) {
    local(root, config.glossary_path);
    check(/\.md$/i.test(config.glossary_path));
  }
  if (Object.hasOwn(config, 'adr_dir')) local(root, config.adr_dir, true);
  distinct([config.adr_dir, config.glossary_path, ...reserved]);
  if (Object.hasOwn(config, 'roles')) validateRoles(config.roles);
}

function userRoles(root) {
  if (!exists(os.homedir())) return {};
  const home = fs.realpathSync(os.homedir());
  if (home === root) return {};
  const raw = read(home);
  if (raw === null) return {};
  const user = strictJSON(raw);
  object(user);
  if (Object.hasOwn(user, 'schema_version')) check(user.schema_version === 1);
  if (!Object.hasOwn(user, 'roles')) return {};
  validateRoles(user.roles);
  return user.roles;
}

const lockManagers = new Map([
  ['package-lock.json', 'npm'],
  ['pnpm-lock.yaml', 'pnpm'],
  ['yarn.lock', 'yarn'],
  ['bun.lock', 'bun'],
  ['bun.lockb', 'bun'],
]);

function declaredManager(value) {
  if (typeof value !== 'string') return;
  const version = /^(npm|pnpm|yarn|bun)@(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}(?:-([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*))?(?:\+[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)?$/;
  const match = version.exec(value);
  if (!match || match[2]?.split('.').some((id) => /^0\d+$/.test(id))) return;
  return match[1];
}

// Only regular root files can supply commands. The preview exposes no script bodies.
function packageEvidence(root) {
  const regular = (name) => {
    const stat = fs.lstatSync(path.join(root, name), { throwIfNoEntry: false });
    return stat?.isFile() && stat.nlink === 1 ? stat : null;
  };
  const locks = [...lockManagers.keys()].filter(regular);
  const managers = new Set(locks.map((name) => lockManagers.get(name)));
  const pkg = regular('package.json');
  let manifest;
  if (pkg && pkg.size <= 1048576) {
    try {
      manifest = strictJSON(fs.readFileSync(path.join(root, 'package.json'), 'utf8'));
      object(manifest);
    } catch {
      manifest = undefined;
    }
  }
  const declared = declaredManager(manifest?.packageManager);
  if (declared) managers.add(declared);
  let reason;
  if ((pkg && !manifest) || (manifest && Object.hasOwn(manifest, 'packageManager') && !declared))
    reason = 'invalid_declaration';
  else if (managers.size > 1) reason = 'conflict';
  else if (!managers.size) reason = 'no_manager';

  const scripts = {};
  for (const name of commands) {
    const script = manifest?.scripts?.[name];
    if (typeof script === 'string' && script.trim()) scripts[name] = script;
  }
  const manager = reason ? undefined : managers.values().next().value;
  const digest = hash(JSON.stringify([locks, manifest?.packageManager, scripts, reason]));
  return { manifest, declared, manager, reason, digest, scripts: Object.keys(scripts) };
}

function suggestions(root, evidence) {
  const values = {};
  if (evidence.manager) {
    for (const name of evidence.scripts) values[name] = evidence.manager + ' run ' + name;
  }
  for (const [key, names, folder] of [
    [
      'glossary-path',
      ['GLOSSARY.md', 'glossary.md', 'docs/glossary.md', 'docs/GLOSSARY.md'],
      false,
    ],
    ['adr-dir', ['docs/adr', 'docs/decisions', 'decisions', 'adr'], true],
  ]) {
    const paths = new Map();
    for (const name of names) {
      const file = local(root, name, folder);
      if (exists(file)) {
        const stat = fs.statSync(file);
        const key = stat.dev + ':' + stat.ino;
        if (!paths.has(key) || fs.readdirSync(path.dirname(file)).includes(path.basename(file)))
          paths.set(key, name);
      }
    }
    if (paths.size === 1) values[key] = paths.values().next().value;
  }
  if (exists(local(root, '.github/ISSUE_TEMPLATE', true))) values['issue-tracker'] = 'github';
  return values;
}

function load(root, evidence = packageEvidence(root)) {
  check(
    root !== path.parse(root).root &&
      (!exists(os.homedir()) || root !== fs.realpathSync(os.homedir())),
  );
  const raw = read(root);
  const before = raw === null ? null : strictJSON(raw);
  if (raw !== null) validate(root, before);
  const detected = suggestions(root, evidence);
  const personal = userRoles(root);
  return { raw, before, detected, personal, evidence };
}

function propose(root, input, options, answers = {}) {
  const { raw, before, detected, personal, evidence } = input;
  const after = { schema_version: 1 };
  if (before?.commands) after.commands = {};
  const sources = {};
  for (const key of ['profile', ...fields]) {
    const field = key.replaceAll('-', '_');
    const prior = commands.includes(key) ? before?.commands?.[key] : before?.[field];
    const explicit = options[key];
    const value =
      explicit ??
      answers[key] ??
      prior ??
      detected[key] ??
      (key === 'profile' ? 'core' : undefined);
    sources[key] =
      explicit !== undefined
        ? 'explicit'
        : answers[key] !== undefined
          ? 'interactive'
          : prior !== undefined
            ? 'existing'
            : detected[key] !== undefined
              ? 'detected'
              : key === 'profile'
                ? 'default'
                : 'unknown';
    if (value === undefined) continue;
    if (commands.includes(key)) (after.commands ??= {})[key] = value;
    else after[field] = key === 'roles' && typeof value === 'string' ? strictJSON(value) : value;
  }
  validate(root, after);
  const roleSources = Object.fromEntries(
    roleNames.map((name) => [
      name,
      personal[name] ? 'user' : after.roles?.[name] ? 'project' : 'unknown',
    ]),
  );
  const next = isDeepStrictEqual(before, after) ? raw : JSON.stringify(after, null, 2) + '\n';
  check(Buffer.byteLength(next) <= 1048576);
  const action = raw === null ? 'create' : raw === next ? 'retain' : 'replace';
  const conflicts = {};
  if (evidence.manager) {
    for (const key of commands) {
      if (sources[key] !== 'existing') continue;
      const saved = /^(npm|pnpm|yarn|bun)\s+run\s+\S/.exec(after.commands[key].trim())?.[1];
      if (saved && saved !== evidence.manager) conflicts[key] = { saved, detected: evidence.manager };
    }
  }
  return {
    raw,
    next,
    personal,
    packageDigest: evidence.digest,
    view: {
      path: relative, action, before, after, sources, roleSources, manager_reason: evidence.reason,
      ...(Object.keys(conflicts).length ? { command_conflicts: conflicts } : {}),
    },
  };
}

function display(value) {
  return JSON.stringify(value, (_key, item) =>
    typeof item === 'string' &&
    /(?:password|secret|api[_-]?key|token|authorization)[=:\s]|:\/\/[^/\s]+@|(?:ghp_|sk-live-|sk-proj-)[a-z0-9_-]+/i.test(
      item,
    )
      ? '[redacted]'
      : item,
  );
}

// Bind approval to the project, exact old and proposed bytes and companion effects.
function preview(root, proposal, effects) {
  const { view, raw, next } = proposal;
  const approval = hash(
    JSON.stringify([
      root,
      raw,
      next,
      proposal.personal,
      proposal.packageDigest,
      effects,
      require('./skill-inventory.json'),
    ]),
  );
  console.log('Project config ' + display({ ...view, hook: effects.hook, approval }));
  return approval;
}

function current(root, proposal) {
  validate(root, proposal.view.after);
  if (packageEvidence(root).digest !== proposal.packageDigest)
    throw Error('Package manager or scripts changed. Preview again.');
  if (!isDeepStrictEqual(userRoles(root), proposal.personal) || read(root) !== proposal.raw)
    throw Error('Project config changed. Preview again.');
}

function publish(root, proposal, companions = () => {}) {
  companions();
  current(root, proposal);
  if (proposal.raw === proposal.next) return;
  const file = local(root, relative);
  const dir = path.dirname(file);
  if (!exists(dir)) fs.mkdirSync(dir, { mode: 0o700 });
  directory(dir);
  const lock = file + '.lock';
  const fd = fs.openSync(lock, 'wx', 0o600);
  const own = fs.fstatSync(fd);
  function owned() {
    const safe = local(root, relative + '.lock');
    const stat = fs.lstatSync(safe, { throwIfNoEntry: false });
    return stat && stat.dev === own.dev && stat.ino === own.ino;
  }
  try {
    fs.writeFileSync(fd, proposal.next);
    fs.fsyncSync(fd);
    companions();
    if (!owned() || fs.readFileSync(lock, 'utf8') !== proposal.next)
      throw Error('Project config staging changed.');
    current(root, proposal);
    if (proposal.raw === null) fs.linkSync(lock, file);
    else fs.renameSync(lock, file);
  } finally {
    fs.closeSync(fd);
    if (owned()) fs.unlinkSync(lock);
  }
}

// Resolve project-owned settings only for a project-local destination.
function projectRoot(destination) {
  const normalize = (p) =>
    process.platform === 'darwin' ? p.replace(/^\/(var|tmp)\//, '/private/$1/') : p;
  const dest = normalize(destination);
  const localDefault = path.join('.agents', 'skills');
  const standard = dest.endsWith(path.sep + localDefault);
  const root = standard ? path.dirname(path.dirname(dest)) : path.dirname(dest);
  if (root === path.parse(root).root || root === normalize(os.homedir())) return null;
  if (!standard && ['.git', '.panda', '.codex'].includes(path.basename(dest).toLowerCase()))
    return null;
  return root;
}

// Reject incompatible future paths even when none of them exist yet.
function checkLayout(root, options, settings) {
  check(projectRoot(options.destination) === root);
  const managed = options.destination.endsWith(path.sep + path.join('.agents', 'skills'))
    ? '.agents/skills'
    : path.basename(options.destination);
  distinct([
    managed,
    relative,
    relative + '.lock',
    ...reserved,
    options.stub,
    settings.glossary_path,
    settings.adr_dir,
    '.codex/hooks.json',
    '.codex/panda-quoted.cjs',
  ]);
}

const reserved = ['.panda/skills-lock.json', '.panda/skills-lock.json.lock'];

// Also check projects configured before the lock paths were reserved.
function checkPinLayout(root) {
  const raw = read(root);
  if (raw !== null) validate(root, strictJSON(raw));
}

function distinct(names) {
  const paths = names
    .filter(Boolean)
    .map((name) => name.normalize('NFC').toLowerCase());
  for (const [i, name] of paths.entries()) {
    for (const other of paths.slice(i + 1)) {
      if (name === other || name.startsWith(other + '/') || other.startsWith(name + '/'))
        throw Error('Project settings conflict with another file or directory.');
    }
  }
}

// Both hosts can address the same project through different path spellings.
// Treat the conventional suffixes consistently even before the folders exist.
function installationRoot(destination) {
  const parent = path.dirname(destination);
  if (
    path.basename(destination).toLowerCase() === 'skills' &&
    ['.agents', '.claude'].includes(path.basename(parent).toLowerCase())
  ) {
    destination = path.join(path.dirname(parent), '.agents', 'skills');
  }
  const root = projectRoot(destination);
  if (!root) return null;
  const here = fs.lstatSync(root, { throwIfNoEntry: false });
  const home = fs.statSync(os.homedir(), { throwIfNoEntry: false });
  if (here && home && here.dev === home.dev && here.ino === home.ino) return null;
  return root;
}

// Keep the raw command internal. Only the public health summary may be printed.
function inspectProject(destination, managed) {
  let root;
  try {
    root = installationRoot(destination);
    if (!root) return { root, info: { status: 'not-applicable' } };
    check(fs.realpathSync(root) === root);
    const raw = read(root);
    if (raw === null) return { root, info: { status: 'absent' } };
    const config = strictJSON(raw);
    validate(root, config);
    userRoles(root);
    const names = resolveProfile(
      require('../profiles.json'),
      config.profile,
      Object.keys(require('./skill-inventory.json')),
    );
    const missing = names.filter((n) => !managed?.includes(n));
    const info = { status: missing.length ? 'mismatch' : 'ok', profile: config.profile, missing };
    return { root, info, verify: config.commands?.verify };
  } catch {
    return { root, info: { status: 'invalid' } };
  }
}

function health(destination, managed) {
  return inspectProject(destination, managed).info;
}

function summary(info) {
  return (
    'Project config: ' +
    info.status +
    (info.profile ? ' (' + info.profile + ')' : '') +
    (info.missing?.length ? ' missing ' + info.missing.join(', ') : '')
  );
}
module.exports = {
  display,
  fields,
  lockManagers,
  packageEvidence,
  load,
  propose,
  preview,
  current,
  publish,
  projectRoot,
  installationRoot,
  checkLayout,
  checkPinLayout,
  health,
  inspectProject,
  summary,
};
