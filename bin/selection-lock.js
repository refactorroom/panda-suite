'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { isDeepStrictEqual: same } = require('node:util');
const { hash, strictJSON } = require('./state');
const { exists, directory, validName } = require('./inventory');
const { resolveProfile } = require('./profiles');
const { installationRoot } = require('./project-config');
const { checkPackage } = require('./contract-checks');

const relative = '.panda/skills-lock.json';

const { identity: releaseIdentity } = require('./release');
// Selections at each release, compared with its tag-bound snapshot in tests. A pin
// expands with its own release's profiles, never the current ones.
const profiles = {
  core: {
    extends: [],
    members: [
      'panda-debugger', 'panda-execute', 'panda-git', 'panda-lead', 'panda-plan',
      'panda-requirements', 'panda-review', 'panda-test',
    ],
  },
  architect: {
    extends: ['core'],
    members: [
      'panda-brainstorm', 'panda-impact', 'panda-refactor', 'panda-research',
      'panda-simplify', 'panda-spec',
    ],
  },
  security: {
    extends: [],
    members: [
      'panda-blue', 'panda-evaris', 'panda-invaris', 'panda-red', 'panda-security',
    ],
  },
  'docs-brand': {
    extends: [],
    members: [
      'panda-learn', 'panda-logo', 'panda-manual', 'panda-write',
    ],
  },
  full: {
    extends: ['architect', 'docs-brand', 'security'],
    members: [
      'buddhist-method', 'panda-clean', 'panda-cognitive', 'panda-correct', 'panda-craft',
      'panda-design', 'panda-examine', 'panda-perf', 'panda-release', 'panda-setup',
      'panda-skill-lab', 'panda-verify-bootstrap',
    ],
  },
};
const added = ['panda-correct', 'panda-design', 'panda-examine', 'panda-verify-bootstrap'];
const released = {
  '2.3.0': {
    commit: '77c9d9ca827e0a73e4d05503602c7ceb149f0d6e',
    inventory_sha256: 'f80ecc98389c41e57724e4d77f9343068e636e38b01e345a0bab7fd4547e1a39',
    profiles,
  },
  '2.2.0': {
    commit: '8155cf9b171bdfdbf357257725a1e04fc0cd07c4',
    inventory_sha256: '25b85b687e80d7919af550d3e75520d363c29dad1da7945c521fae574ff50706',
    profiles: {
      ...profiles,
      full: { ...profiles.full, members: profiles.full.members.filter((n) => !added.includes(n)) },
    },
  },
};

function check(ok, message = 'Invalid project lock. Check the selection and file digests.') {
  if (!ok) throw Error(message);
}

function unavailable() {
  throw Object.assign(
    Error('Pinned release unavailable. Use the exact package or review update --repin.'),
    { code: 'PIN_UNAVAILABLE' },
  );
}

function read(root) {
  if (!root) return null;
  for (let p = root; p !== path.dirname(p); p = path.dirname(p)) {
    if (exists(p)) directory(p);
  }
  const file = path.join(root, relative);
  if (exists(path.dirname(file))) directory(path.dirname(file));
  if (!exists(file)) return null;
  const stat = fs.lstatSync(file);
  check(stat.isFile() && stat.nlink === 1 && stat.size <= 1048576);
  const bytes = fs.readFileSync(file);
  const raw = bytes.toString('utf8');
  check(Buffer.from(raw).equals(bytes));
  return { raw, dev: stat.dev, ino: stat.ino };
}

function source() {
  let release;
  try {
    release = releaseIdentity();
  } catch {
    throw Error('Local release index or projection mismatch.');
  }
  if (!release.current.commit) unavailable();
  const contract = checkPackage();
  check(typeof contract !== 'string', 'Package files do not match the reviewed inventory.');
  return { contract, ...release };
}

function named(names) {
  check(
    Array.isArray(names) &&
      names.length &&
      new Set(names).size === names.length &&
      names.every((n) => typeof n === 'string' && validName(n)),
    'Expected unique skill names.',
  );
  return { names: [...names].sort() };
}

function expand(
  selector,
  registry = require('../profiles.json'),
  available = Object.keys(require('./skill-inventory.json')).sort(),
) {
  if (selector.profile) return resolveProfile(registry, selector.profile, available);
  return selector.all ? available : selector.names;
}

function build(selector, current) {
  const inventory = require('./skill-inventory.json');
  const skills = {};
  for (const name of expand(selector)) {
    check(Object.hasOwn(inventory, name), 'Skill missing from pinned package.');
    const files = inventory[name];
    skills[name] = Object.fromEntries(
      Object.keys(files)
        .sort()
        .map((k) => [k, files[k]]),
    );
  }
  return { schema_version: 1, package: 'panda-suite', ...current, selector, skills };
}

// Only compare an old pin for explicit migration. Never install substitutes.
function recorded(pin, identity, old, approved) {
  const registry = { schema_version: 1, profiles: old.profiles };
  const skills = {};
  for (const name of expand(pin.selector, registry, Object.keys(approved).sort())) {
    const files = pin.skills?.[name];
    check(files && typeof files === 'object' && Object.hasOwn(approved, name));
    const entries = Object.keys(files)
      .sort()
      .map((k) => [k, files[k]]);
    check(hash(JSON.stringify(entries)) === approved[name]);
    skills[name] = files;
  }
  const { selector } = pin;
  return { schema_version: 1, package: 'panda-suite', ...identity, selector, skills };
}

function validate(pin, { contract, current, development }, repin) {
  check(pin?.schema_version === 1 && pin.package === 'panda-suite');
  const { version, commit, inventory_sha256, selector } = pin;
  check(
    typeof version === 'string' &&
      /^\d+\.\d+\.\d+$/.test(version) &&
      typeof commit === 'string' &&
      /^[a-f0-9]{40}$/.test(commit),
  );
  const identity = { version, commit, inventory_sha256 };
  const old = Object.hasOwn(released, version) ? released[version] : null;
  const previous =
    old !== null && commit === old.commit && inventory_sha256 === old.inventory_sha256;
  const preview = same(identity, development);
  if (!previous && !preview && version !== current.version) unavailable();
  check(
    previous || preview || same(identity, current),
    'Project lock commit or inventory digest mismatch.',
  );
  check(selector && Object.keys(selector).length === 1);
  if (Object.hasOwn(selector, 'profile'))
    check(
      typeof selector.profile === 'string' &&
        Object.hasOwn(
          previous ? old.profiles : require('../profiles.json').profiles,
          selector.profile,
        ),
    );
  else if (Object.hasOwn(selector, 'names')) check(same(named(selector.names), selector));
  else check(selector.all === true);
  const expected = previous
    ? recorded(pin, identity, old, contract.legacy['v' + version])
    : build(selector, preview ? development : current);
  check(same(pin, expected));
  if ((previous || preview) && !repin) unavailable();
}

function open(options) {
  const root = installationRoot(options.destination);
  const image = read(root);
  const explicit = options.writeLock || options.repin;
  if (explicit) check(root, 'Select a project-local --destination for the lock.');
  const session = { root, image, explicit, active: Boolean(image || explicit) };
  unchanged(session);
  if (!session.active) return session;
  const verified = source();
  const pin = image ? strictJSON(image.raw) : null;
  if (image) validate(pin, verified, options.repin);
  const request = options.profile
    ? { profile: options.profile }
    : options.all
      ? { all: true }
      : options.names.length
        ? named(options.names)
        : null;
  if (pin && request && !options.repin)
    check(
      same(pin.selector, request),
      'Selector conflicts with project lock. Review update --repin.',
    );
  return { ...session, current: verified.current, pin, selector: request ?? pin?.selector };
}

function unchanged(session, publishing = false) {
  if (!session.root) return;
  if (session.explicit) require('./project-config').checkPinLayout(session.root);
  check(same(session.image, read(session.root)), 'Project lock changed. Preview again.');
  if (!publishing)
    check(
      !exists(path.join(session.root, relative + '.lock')),
      'Project lock write pending. Check ownership before retrying.',
    );
}

// Match the complete additive result. A mixed selection becomes one named list.
function plan(session, options, state, refresh = []) {
  const { pin, selector } = session;
  const managed = Object.keys(state.skills);
  const requested = selector ? expand(selector) : managed;
  const names = [...new Set([...managed, ...requested])].sort();
  const after = build(selector && same(requested, names) ? selector : named(names), session.current);
  if (pin && !options.repin)
    check(same(pin, after), 'Managed selection conflicts with project lock.');
  const action = !pin ? 'create' : same(pin, after) ? 'retain' : 'replace';
  const result = {
    add: [],
    replace: [],
    retain: [],
    conflicts: [],
    lock: { path: relative, action, before: pin, after },
  };
  for (const name of names) {
    if (!Object.hasOwn(state.skills, name)) result.add.push(name);
    else if (same(state.skills[name].files, after.skills[name])) {
      result.retain.push(name);
      if (requested.includes(name) && state.skills[name].installedVersion !== after.version)
        refresh.push(name);
    } else if (options.command === 'update') result.replace.push(name);
    else throw Error('Managed bytes differ from the lock. Preview update first.');
  }
  return result;
}

function matches(state, pin) {
  const managed = Object.fromEntries(
    Object.entries(state?.skills ?? {}).map(([name, row]) => [name, row.files]),
  );
  return same(managed, pin.skills);
}

function publish(session, proposal, verifyManaged) {
  const { root, image } = session;
  unchanged(session);
  if (proposal.action === 'retain') return;
  const file = path.join(root, relative);
  const dir = path.dirname(file);
  if (!exists(dir)) fs.mkdirSync(dir, { mode: 0o700 });
  directory(dir);
  const staging = file + '.lock';
  const fd = fs.openSync(staging, 'wx', 0o600);
  const own = fs.fstatSync(fd);
  function owned() {
    directory(dir);
    const stat = fs.lstatSync(staging, { throwIfNoEntry: false });
    return stat && stat.dev === own.dev && stat.ino === own.ino;
  }
  try {
    const bytes = JSON.stringify(proposal.after, null, 2) + '\n';
    fs.writeFileSync(fd, bytes);
    fs.fsyncSync(fd);
    check(matches(verifyManaged(), proposal.after), 'Managed selection changed.');
    check(
      owned() && fs.fstatSync(fd).nlink === 1 && fs.readFileSync(staging, 'utf8') === bytes,
      'Project lock staging changed.',
    );
    unchanged(session, true);
    if (!image) fs.linkSync(staging, file);
    else fs.renameSync(staging, file);
  } finally {
    fs.closeSync(fd);
    if (owned()) fs.unlinkSync(staging);
  }
}

function health(dest, state, drift) {
  try {
    const root = installationRoot(dest);
    if (!root) return { status: 'not-applicable' };
    const image = read(root);
    if (exists(path.join(root, relative + '.lock'))) return { status: 'interrupted' };
    if (!image) return { status: 'absent' };
    const pin = strictJSON(image.raw);
    validate(pin, source(), false);
    return {
      status: !drift?.length && matches(state, pin) ? 'ok' : 'mismatch',
      version: pin.version,
      commit: pin.commit,
    };
  } catch (e) {
    return { status: e.code === 'PIN_UNAVAILABLE' ? 'unavailable' : 'invalid' };
  }
}

const blocked = (info) => !['absent', 'not-applicable', 'ok'].includes(info.status);
const summary = (info) =>
  'Project lock: ' +
  info.status +
  (blocked(info) ? '. Preserve project files and check the pinned package before retrying.' : '');
module.exports = { released, open, unchanged, plan, publish, health, blocked, summary };
