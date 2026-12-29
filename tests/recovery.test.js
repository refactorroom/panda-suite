const test = require('node:test'),
  assert = require('node:assert/strict');
const fs = require('node:fs'),
  path = require('node:path');
const fixture = require('./cli-fixture');

test('first install and v1 restore', (t) => {
  const { run, state, read } = fixture(t);
  run(['install', '--skill', 'panda-plan']);
  run(['doctor']);
  const v1 = JSON.stringify({
    schemaVersion: 1,
    packageVersion: '1.10.0',
    skills: { 'panda-plan': { files: read().skills['panda-plan'].files } },
  });
  run(['rollback', '--dry-run']);
  run(['rollback']);
  assert.ok(!fs.existsSync(state));
  run(['install', '--skill', 'panda-plan']);
  fs.writeFileSync(state, v1);
  run(['doctor']);
  assert.equal(fs.readFileSync(state, 'utf8'), v1);
  run(['install', '--skill', 'panda-test']);
  assert.equal(read().skills['panda-plan'].installedVersion, null);
  run(['rollback']);
  assert.equal(fs.readFileSync(state, 'utf8'), v1);
});
test('corrupt backup, tampered file or duplicate state keys refuse mutation', (t) => {
  const { run, cwd, dest, state, read } = fixture(t);
  run(['install', '--skill', 'panda-plan']);
  const snapshot = path.join(cwd, read().previous.path);
  const before = fs.readFileSync(state);
  fs.appendFileSync(snapshot, ' ');
  run(['rollback'], 1);
  assert.deepEqual(fs.readFileSync(state), before);
  fs.appendFileSync(path.join(dest, 'panda-plan/SKILL.md'), 'local');
  assert.match(run(['doctor'], 1), /changed/);
  fs.writeFileSync(state, '{"schemaVersion":2,' + before.toString().slice(1));
  assert.match(run(['doctor'], 1), /Duplicate/);
});

test('untrusted archive metadata cannot override verified restore inputs', (t) => {
  const { run, read, cwd, state } = fixture(t);
  run(['install', '--skill', 'panda-plan']);
  const s = read();
  const file = path.join(cwd, s.previous.path);
  const original = fs.readFileSync(file, 'utf8');
  fs.writeFileSync(state, JSON.stringify({ ...s, schemaVersion: 1 }));
  run(['doctor'], 1);
  fs.writeFileSync(
    state,
    JSON.stringify({ ...s, transactionId: require('node:crypto').randomUUID() }),
  );
  run(['doctor'], 1);
  const tampered = JSON.stringify({ ...JSON.parse(original), prior: {}, file: 'wrong' });
  fs.writeFileSync(file, tampered);
  s.previous.digest = require('node:crypto').createHash('sha256').update(tampered).digest('hex');
  fs.writeFileSync(state, JSON.stringify(s));
  run(['rollback'], 1);
  assert.deepEqual(read(), s);
});

test('new snapshot corruption before commit retains original rollback point', (t) => {
  const { run, cwd, state, read } = fixture(t);
  run(['install', '--skill', 'panda-plan']);
  const prior = fs.readFileSync(state);
  const hook = path.join(cwd, 'fault.cjs');
  fs.writeFileSync(
    hook,
    `const fs=require('fs'),write=fs.writeFileSync;
  fs.writeFileSync=function(file,body,...args){
    if(typeof body==='string' && body.startsWith('{"raw":')) body+=' ';
    return write(file,body,...args)
  }`,
  );
  run(['install', '--skill', 'panda-git'], 1, { NODE_OPTIONS: '--require=' + hook });
  assert.deepEqual(fs.readFileSync(state), prior);
  assert.ok(fs.existsSync(path.join(cwd, read().previous.path)));
});

test('updating refuses policy drift and preserves unmanaged collisions', (t) => {
  const { run, dest, state } = fixture(t);
  run(['install', '--skill', 'panda-clean']);
  const policy = path.join(dest, 'panda-clean/agents/openai.yaml');
  const original = fs.readFileSync(policy);
  const saved = fs.readFileSync(state);
  fs.appendFileSync(policy, '# local override\n');
  run(['update'], 1);
  assert.deepEqual(
    fs.readFileSync(policy),
    Buffer.concat([original, Buffer.from('# local override\n')]),
  );
  fs.writeFileSync(policy, original);
  fs.mkdirSync(path.join(dest, 'panda-red'));
  run(['update', '--profile', 'full'], 1);
  assert.deepEqual(fs.readFileSync(state), saved);
  assert.deepEqual(fs.readdirSync(path.join(dest, 'panda-red')), []);
});

test('managed rollback preserves human edits and reports the remaining project mismatch', (t) => {
  const { run: invoke, cwd, read } = fixture(t);
  const run = (args, code) => invoke(args, code, { HOME: path.join(cwd, 'home') });
  run(['install', '--skill', 'panda-plan']);
  run(['init', '--yes']);
  fs.mkdirSync(path.join(cwd, '.panda'));
  const file = path.join(cwd, '.panda/config.json');
  const edited = '{"schema_version":1,"profile":"core","issue_tracker":"edited"}\n';
  fs.writeFileSync(file, edited);
  for (const args of [['rollback', '--dry-run'], ['rollback']]) {
    assert.match(run(args), /Project files preserved.*mismatch/);
    assert.equal(fs.readFileSync(file, 'utf8'), edited);
  }
  assert.deepEqual(Object.keys(read().skills), ['panda-plan']);
});
