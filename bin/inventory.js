'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

const sourceRoot = path.join(__dirname, '..', 'skills');
// npm omits .gitignore files from packages; restore their original bytes in staging.
const packagedFiles = require('./packaged-files.json');

const validName = (name) => /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(name);
const exists = (p) => {
  try {
    fs.lstatSync(p);
    return true;
  } catch (e) {
    if (e.code === 'ENOENT') return false;
    throw e;
  }
};
function directory(p) {
  const stat = fs.lstatSync(p);
  if (!stat.isDirectory() || stat.isSymbolicLink()) throw Error(`Unsafe directory: ${p}`);
}
function tree(root) {
  directory(root);
  const files = Object.create(null);
  function walk(dir, prefix) {
    for (const entry of fs
      .readdirSync(dir, { withFileTypes: true })
      .sort((a, b) => a.name.localeCompare(b.name))) {
      const rel = prefix ? `${prefix}/${entry.name}` : entry.name;
      const full = path.join(dir, entry.name);
      const stat = fs.lstatSync(full);
      if (stat.isSymbolicLink()) throw Error(`Symlink refused: ${full}`);
      if (stat.isDirectory()) walk(full, rel);
      else if (stat.isFile())
        files[rel] = crypto.createHash('sha256').update(fs.readFileSync(full)).digest('hex');
      else throw Error(`Unsupported file: ${full}`);
    }
  }
  walk(root, '');
  return files;
}
function equal(a, b) {
  const keys = Object.keys(a).sort();
  return keys.length === Object.keys(b).length && keys.every((key) => a[key] === b[key]);
}
function checked(folder, expected) {
  if (!equal(tree(folder), expected)) throw Error('Missing or changed managed files: ' + folder);
}
function stage(name, dest) {
  const src = path.join(sourceRoot, name);
  tree(src); // reject symlinks before restoring omitted files
  fs.cpSync(src, dest, { recursive: true, errorOnExist: true, force: false });
  for (const [file, content] of Object.entries(packagedFiles)) {
    const prefix = 'skills/' + name + '/';
    if (!file.startsWith(prefix)) continue;
    const parts = file.slice(prefix.length).split('/');
    if (parts.some((x) => !x || x === '.' || x === '..' || /[\\:]/.test(x)))
      throw Error('Unsafe packaged path');
    const output = path.join(dest, ...parts);
    if (!exists(output)) {
      fs.mkdirSync(path.dirname(output), { recursive: true });
      fs.writeFileSync(output, Buffer.from(content, 'base64'), { flag: 'wx' });
    }
  }
  checked(dest, require('./skill-inventory.json')[name]);
}
module.exports = { tree, equal, checked, stage, validName, exists, directory, sourceRoot };
