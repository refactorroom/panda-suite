'use strict';
const path = require('node:path');
const fs = require('node:fs');
const { randomUUID } = require('node:crypto');
const { stage, checked, exists } = require('./inventory');
const { durable, readRaw, verifyInstalled, stateName, journalName, hash } = require('./state');
const { snapshot, previous } = require('./recovery');
const version = require('../package.json').version;

function transact(dest, before, state, names, restore, old, guard = () => {}, refresh = []) {
  const id = randomUUID(),
    journal = path.join(dest, journalName);
  const stateFile = path.join(dest, stateName);
  const staged = path.join(journal, 'staged'),
    backup = path.join(journal, 'backup');
  const moved = [],
    created = [];
  const next = restore ? restore.prior : structuredClone(state);
  let committed = false,
    archive;
  fs.mkdirSync(journal, { mode: 0o700 });
  try {
    fs.mkdirSync(staged);
    fs.mkdirSync(backup);
    if (before !== null) durable(path.join(journal, 'state.before'), before);
    if (!restore) {
      for (const r of Object.values(next.skills)) r.installedVersion ??= null;
      for (const name of refresh) next.skills[name].installedVersion = version;
      for (const name of names) {
        stage(name, path.join(staged, name));
        next.skills[name] = {
          files: require('./skill-inventory.json')[name],
          installedVersion: version,
        };
      }
      archive = snapshot(dest, id, state, before);
      Object.assign(next, {
        schemaVersion: 2,
        packageVersion: version,
        transactionId: id,
        previous: archive,
      });
    } else {
      for (const [key, item] of Object.entries(restore.files)) {
        const file = path.join(staged, key);
        fs.mkdirSync(path.dirname(file), { recursive: true });
        fs.writeFileSync(file, Buffer.from(item.bytes, 'base64'), { flag: 'wx', mode: item.mode });
      }
      verifyInstalled(staged, next);
      if (next.schemaVersion === 2) Object.assign(next, { transactionId: id, previous: null });
    }
    const after =
      restore && next.schemaVersion === 1 ? restore.raw : JSON.stringify(next, null, 2) + '\n';
    const stateAfter = path.join(journal, 'state.after');
    if (after !== null) durable(stateAfter, after);
    durable(
      path.join(journal, 'intent.json'),
      JSON.stringify({
        id,
        names,
        rollback: Boolean(restore),
        before: before === null ? null : hash(before),
        after: after === null ? null : hash(after),
        archive,
        retire: state.previous,
      }),
    );
    verifyInstalled(dest, state);
    if (readRaw(stateFile) !== before) throw Error('State changed before replacement');
    guard();
    for (const name of names) {
      const target = path.join(dest, name),
        source = path.join(staged, name);
      durable(path.join(journal, 'start-' + name), name);
      if (Object.hasOwn(state.skills, name)) {
        checked(target, state.skills[name].files);
        fs.renameSync(target, path.join(backup, name));
        moved.push(name);
        checked(path.join(backup, name), state.skills[name].files);
        if (Object.hasOwn(next.skills, name)) {
          if (exists(target)) throw Error('Late collision: ' + target);
          fs.renameSync(source, target);
          created.push(name);
        }
      } else {
        fs.mkdirSync(target);
        created.push(name);
        for (const entry of fs.readdirSync(source)) {
          fs.cpSync(path.join(source, entry), path.join(target, entry), {
            recursive: true,
            force: false,
            errorOnExist: true,
          });
        }
      }
      durable(path.join(journal, 'done-' + name), name);
    }
    verifyInstalled(dest, next);
    // Verify the persisted bytes under the lock before publication.
    if (archive) previous(dest, next);
    if (old) previous(dest, state);
    if (readRaw(stateFile) !== before) throw Error('State changed before commit');
    guard();
    if (after === null) fs.unlinkSync(stateFile);
    else fs.renameSync(stateAfter, stateFile);
    committed = true;
    if (archive) previous(dest, next);
    if (old) {
      const data = readRaw(old.file);
      if (!data || hash(data) !== state.previous.digest) throw Error('Prior snapshot changed');
      fs.unlinkSync(old.file);
    }
    fs.rmSync(journal, { recursive: true });
  } catch (e) {
    if (committed) throw Error('Committed with cleanup pending: ' + e.message);
    try {
      if (readRaw(stateFile) !== before) throw Error('State changed');
      for (const name of created.reverse()) {
        const target = path.join(dest, name);
        checked(target, next.skills[name].files);
        fs.renameSync(target, path.join(journal, 'failed-' + name));
      }
      for (const name of moved.reverse()) {
        const target = path.join(dest, name);
        if (exists(target)) throw Error('Cannot overwrite ' + target);
        fs.renameSync(path.join(backup, name), target);
      }
      if (archive) {
        const file = path.join(path.dirname(dest), archive.path);
        if (hash(readRaw(file)) === archive.digest) fs.unlinkSync(file);
      }
      fs.rmSync(journal, { recursive: true });
    } catch (failure) {
      throw Error(e.message + '; recovery incomplete: ' + failure.message + '. Preserve ' + journal);
    }
    throw e;
  }
}
module.exports = { transact };
