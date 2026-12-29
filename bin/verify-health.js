'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { readGuide } = require('../skills/panda-verify-bootstrap/scripts/bootstrap.cjs');

const roots = ['.agents/skills', '.claude/skills'];

// Recognize explicit selections as data. Never expand or evaluate a command.
function reference(command) {
  if (!command) return null;
  const named = /^\$?(verify-[a-z][a-z0-9-]*)$/.exec(command.trim());
  if (named) return { name: named[1] };
  const match =
    /^(?:node\s+)?(?:\.\/)?(\.(?:agents|claude)\/skills)\/(verify-[a-z][a-z0-9-]*)\/(SKILL\.md|run\.cjs)(?:\s+(.*))?$/.exec(
      command.trim(),
    );
  if (match) {
    const ref = { folder: match[1], name: match[2] };
    if (match[3] === 'run.cjs')
      ref.approval = /^--approved\s+([a-f0-9]{64})$/.exec(match[4])?.[1] || '';
    return ref;
  }
  if (/(?:^|\s)\$verify-|[\\/]verify-[^\s]*[\\/](?:SKILL\.md|run\.cjs)/.test(command))
    throw Error('Unsafe verifier reference');
  return null;
}

function health({ root, verify }) {
  if (!root) return { status: 'not-applicable' };
  const guides = [];
  try {
    if (fs.realpathSync(root) !== root) throw Error();
    const ref = reference(verify);
    for (const folder of roots) {
      const dir = path.join(root, folder);
      const parent = fs.lstatSync(path.dirname(dir), { throwIfNoEntry: false });
      if (!parent) continue;
      if (!parent.isDirectory()) throw Error();
      const stat = fs.lstatSync(dir, { throwIfNoEntry: false });
      if (!stat) continue;
      if (!stat.isDirectory()) throw Error();
      for (const name of fs.readdirSync(dir).sort()) {
        if (!name.startsWith('verify-')) continue;
        if (!/^verify-[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(name) || name.length > 55) throw Error();
        let status;
        try {
          const { map, current, previous, mapDigest } = readGuide(root, folder, name.slice(7));
          const outdated =
            ref?.folder === folder &&
            ref.name === name &&
            ref.approval !== undefined &&
            ref.approval !== mapDigest;
          status = outdated || previous || map.revision !== current.revision ? 'stale' : 'ok';
        } catch {
          status = 'invalid';
        }
        guides.push({ path: folder + '/' + name, status });
      }
    }
    if (ref) {
      const matched = guides.filter((g) =>
        ref.folder ? g.path === ref.folder + '/' + ref.name : g.path.endsWith('/' + ref.name),
      );
      if (!matched.length) return { status: 'missing', guides };
      if (matched.length !== 1) return { status: 'invalid', guides };
    }
    const status = ['invalid', 'stale'].find((s) => guides.some((g) => g.status === s));
    return { status: status || (guides.length ? 'ok' : 'absent'), guides };
  } catch {
    return { status: 'invalid', guides };
  }
}

function summary(info) {
  return (
    'Verifier: ' +
    info.status +
    ' (offline only)' +
    (info.guides || []).map((g) => ' ' + g.path + '=' + g.status).join('')
  );
}
const blocked = (info) => ['invalid', 'stale', 'missing'].includes(info.status);
module.exports = { health, summary, blocked };
