const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { spawnSync, execFileSync } = require('node:child_process');

function fixture(t) {
  const home = fs.realpathSync.native(fs.mkdtempSync(path.join(os.tmpdir(), 'panda-init-')));
  t.after(() => fs.rmSync(home, { recursive: true, force: true }));
  const cwd = path.join(home, "Panda's project");
  fs.mkdirSync(cwd);
  const dir = path.join(cwd, '.codex');
  const file = path.join(dir, 'hooks.json');
  const script = path.join(dir, 'panda-quoted.cjs');
  function run(args = [], extra = {}, status = 0) {
    const result = spawnSync(process.execPath, [path.resolve(__dirname, '../bin/panda-suite.js'),
      'init', '--non-interactive', ...args], {cwd, encoding: 'utf8',
      env: {...process.env, HOME: home, CODEX_HOME: path.join(home, '.codex'), ...extra}});
    assert.equal(result.status, status, result.stderr);
    return result.stdout + result.stderr;
  }
  return {home, cwd, dir, file, script, run};
}

test('fresh init previews then installs a self-contained project guard once', (t) => {
  plainHook(t);
  approvedHook(t);
  lateConfigEdit(t);
  const {home, cwd, file, script, run} = fixture(t);
  const preload = path.join(home, 'late.cjs');
  fs.writeFileSync(preload, [
    "const fs=require('fs'), write=fs.writeFileSync;",
    "fs.writeFileSync=function(f,...args) {write(f,...args);",
    "if(f===" + JSON.stringify(script) + ") write(" + JSON.stringify(file) + ", 'human');};",
  ].join('\n'));
  const args = ['--project-config'];
  const preview = run([...args, '--dry-run']);
  const {approval} = JSON.parse(preview.split('Project config ')[1]);
  const message = run([...args, '--approve-config', approval], {NODE_OPTIONS:'--require=' + preload}, 1);
  assert.match(message, /Managed installation complete.*script created, config pending/);
  assert.equal(fs.readFileSync(file, 'utf8'), 'human');
  assert.ok(fs.existsSync(script));
  assert.ok(!fs.existsSync(path.join(cwd, '.panda/config.json')));
  assert.ok(fs.existsSync(path.join(cwd, '.agents/skills/.panda-suite-state.json')));
});

function lateConfigEdit(t) {
  const {home, cwd, file, run} = fixture(t);
  const config = path.join(cwd, '.panda/config.json');
  fs.mkdirSync(path.dirname(config));
  fs.writeFileSync(config, '{"schema_version":1,"profile":"core"}');
  const preload = path.join(home, 'edit.cjs');
  fs.writeFileSync(preload, [
    "const fs=require('fs'), read=fs.readFileSync;",
    "fs.readFileSync=function(f,...args){",
    "if(f===" + JSON.stringify(file) + " && fs.existsSync('.panda/config.json.lock'))",
    "fs.writeFileSync('.panda/config.json','human'); return read(f,...args);};",
  ].join('\n'));
  const args = ['--project-config', '--test', 'make test'];
  const {approval} = JSON.parse(run([...args, '--dry-run']).split('Project config ')[1]);
  const message = run([...args, '--approve-config', approval], {NODE_OPTIONS:'--require=' + preload}, 1);
  assert.match(message, /Managed installation complete.*Hook created.*changed/);
  assert.equal(fs.readFileSync(config, 'utf8'), 'human');
}

function approvedHook(t) {
  const {home, cwd, dir, file, script, run} = fixture(t);
  const hash = require('../bin/state').hash;
  const args = ['--project-config'];
  const plan = env => JSON.parse(run([...args, '--dry-run'], env)
    .split('Project config ')[1].split('\n')[0]);
  const preload = path.join(home, 'path.cjs');
  const other = path.join(home, 'other-node');
  fs.copyFileSync(process.execPath, other);
  fs.writeFileSync(preload, 'process.execPath = ' + JSON.stringify(other));
  const changed = {NODE_OPTIONS:'--require=' + preload};
  const first = plan(), second = plan(changed);
  assert.notEqual(first.hook.command, second.hook.command);
  assert.notEqual(first.approval, second.approval);
  const approved = [...args, '--approve-config', first.approval];
  run(approved, changed, 1);
  assert.deepEqual(fs.readdirSync(cwd), []);
  fs.mkdirSync(dir);
  fs.writeFileSync(script, 'human');
  run(approved, {}, 1);
  assert.equal(fs.readFileSync(script, 'utf8'), 'human');
  assert.deepEqual(fs.readdirSync(cwd), ['.codex']);
  fs.unlinkSync(script);
  run(approved);
  assert.equal(first.hook.script.sha256, hash(fs.readFileSync(script)));
  assert.equal(first.hook.config.sha256, hash(fs.readFileSync(file)));
  assert.equal(first.hook.command, JSON.parse(fs.readFileSync(file)).hooks.UserPromptSubmit[0].hooks[0].command);
}

function plainHook(t) {
  const {home, cwd, dir, file, script, run} = fixture(t);
  fs.writeFileSync(path.join(cwd, 'package.json'), JSON.stringify({type:'module'}));
  assert.match(run(['--dry-run']), /hooks.json/);
  assert.ok(!fs.existsSync(dir));
  assert.match(run(), /trust/i);
  assert.ok(!fs.existsSync(path.join(home, '.codex')));
  assert.deepEqual(fs.readFileSync(script), fs.readFileSync(require.resolve('../bin/codex-quoted')));
  const [entry] = JSON.parse(fs.readFileSync(file)).hooks.UserPromptSubmit[0].hooks;
  for (const [prompt, block] of [['Explain `$panda-clean`', true], ['$panda-clean Preview', false]]) {
    const answer = execFileSync('/bin/sh', ['-c', entry.command], {cwd:home,
      input:JSON.stringify({hook_event_name:'UserPromptSubmit',prompt})});
    assert.equal(JSON.parse(answer).decision === 'block', block);
  }
  fs.unlinkSync(file);
  run();
  assert.ok(!fs.existsSync(file));
}

test('preserve hook conflicts, symlinked directories and user homes', (t) => {
  for (const kind of ['file', 'script', 'link', 'home', 'codex', 'opt-out', 'custom']) {
    const {home, cwd, dir, file, script, run} = fixture(t);
    const args = kind === 'opt-out' ? ['--no-codex-hook'] :
      kind === 'custom' ? ['--destination', path.join(cwd, 'other')] : [];
    if (kind === 'link') fs.symlinkSync(home, dir, 'dir');
    if (kind === 'file' || kind === 'script') {
      fs.mkdirSync(dir);
      fs.writeFileSync(kind === 'file' ? file : script, 'keep');
    }
    run(args, kind === 'home' ? {HOME:cwd} : kind === 'codex' ? {CODEX_HOME:dir} : {});
    for (const name of [file, script]) {
      if (name === (kind === 'file' ? file : kind === 'script' ? script : null)) {
        assert.equal(fs.readFileSync(name, 'utf8'), 'keep');
      } else assert.ok(!fs.existsSync(name), kind);
    }
  }
});

test('failed skill install and existing managed projects do not acquire hooks', (t) => {
  const {cwd, dir, run} = fixture(t);
  const conflict = path.join(cwd, '.agents/skills/panda-execute');
  fs.mkdirSync(conflict, {recursive:true});
  run(['--profile','full'], {}, 1);
  assert.ok(!fs.existsSync(dir));
  fs.rmdirSync(conflict);
  run(['--no-codex-hook']);
  run();
  assert.ok(!fs.existsSync(dir));
});
