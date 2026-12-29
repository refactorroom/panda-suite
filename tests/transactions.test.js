const test = require('node:test'),
  assert = require('node:assert/strict');
const fs = require('node:fs'),
  path = require('node:path');
const fixture = require('./cli-fixture');

for (const point of ['before', 'after', 'rollback']) {
  test('interruption ' + point + ' state commit preserves journal and blocks writes', (t) => {
    const { run, cwd, dest } = fixture(t);
    const hook = path.join(cwd, 'stop.cjs');
    run(['install', '--skill', 'panda-plan']);
    run(['install', '--skill', 'panda-test']);
    fs.writeFileSync(
      hook,
      `const fs=require('fs'),rename=fs.renameSync;
fs.renameSync=(a,b)=>{
  if(!a.endsWith('state.after')) return rename(a,b);
  if('${point}'==='before') process.exit(88);
  rename(a,b);
  process.exit(88);
}`,
    );
    if (point !== 'rollback') {
      const m = fixture(t);
      m.run(['install', '--skill', 'panda-plan']);
      const stale = m.read();
      stale.skills['panda-plan'].installedVersion = '2.2.0';
      fs.writeFileSync(m.state, JSON.stringify(stale));
      m.run(['update'], 88, {NODE_OPTIONS: '--require=' + hook});
      assert.match(m.run(['doctor'], 1), point === 'before' ? /Interrupted/ : /cleanup pending/);
      assert.equal(m.read().skills['panda-plan'].installedVersion,
        point === 'before' ? '2.2.0' : require('../package.json').version);
    }
    run(point === 'rollback' ? ['rollback'] : ['install', '--skill', 'panda-git'], 88, {
      NODE_OPTIONS: '--require=' + hook,
    });
    assert.match(run(['doctor'], 1), point === 'before' ? /Interrupted/ : /cleanup pending/);
    run(['update'], 1);
    assert.ok(fs.existsSync(path.join(dest, '.panda-suite-transaction')));
  });
}

test('abort between backup and staged rename retains the journal and moved bytes', (t) => {
  mixedUpdate(t);
  const { run, cwd, dest } = fixture(t);
  run(['install', '--skill', 'panda-plan']);
  run(['install', '--skill', 'panda-test']);
  const hook = path.join(cwd, 'crash.cjs');
  fs.writeFileSync(
    hook,
    `const fs=require('fs'),rename=fs.renameSync;
    fs.renameSync=(a,b)=>{rename(a,b); if(b.includes('/backup/')) process.exit(88);}`,
  );
  run(['rollback'], 88, { NODE_OPTIONS: '--require=' + hook });
  assert.match(run(['doctor'], 1), /Interrupted/);
  assert.ok(
    fs.existsSync(path.join(dest, '.panda-suite-transaction', 'backup', 'panda-plan', 'SKILL.md')),
  );
});

function mixedUpdate(t) {
  const {cwd, dest, state, run, read} = fixture(t);
  const {tree} = require('../bin/inventory');
  run(['install', '--profile', 'core']);
  run(['install', '--skill', 'panda-logo']);
  const old = read();
  const changed = path.join(dest, 'panda-plan');
  fs.appendFileSync(path.join(changed, 'SKILL.md'), '\nPrevious release\n');
  old.skills['panda-plan'].files = {...tree(changed)};
  for (const row of Object.values(old.skills)) row.installedVersion = '2.2.0';
  fs.writeFileSync(state, JSON.stringify(old));
  const before = tree(dest);
  const args = ['update', '--profile', 'core'];
  const plan = JSON.parse(run([...args, '--dry-run']));
  assert.deepEqual(plan.replace, ['panda-plan']);
  assert.equal(plan.refresh.length, 7);
  const fault = path.join(cwd, 'fail.cjs');
  fs.writeFileSync(fault, "const fs=require('fs'), rename=fs.renameSync;" +
    "fs.renameSync=(a,b)=>{if(a.endsWith('state.after')) throw Error('fault');rename(a,b)}");
  assert.match(run(args, 1, {NODE_OPTIONS:'--require=' + fault}), /fault/);
  assert.deepEqual(tree(dest), before);
  run(args);
  assert.equal(read().skills['panda-logo'].installedVersion, '2.2.0');
  for (const name of [...plan.replace, ...plan.refresh])
    assert.equal(read().skills[name].installedVersion, require('../package.json').version);
  const updated = tree(dest);
  run(args);
  assert.deepEqual(tree(dest), updated);
  run(['rollback']);
  assert.deepEqual(read().skills, old.skills);
  assert.deepEqual({...tree(changed)}, old.skills['panda-plan'].files);
  fs.appendFileSync(path.join(dest, 'panda-test/SKILL.md'), 'human');
  const edited = tree(dest);
  run(args, 1);
  assert.deepEqual(tree(dest), edited);
}
