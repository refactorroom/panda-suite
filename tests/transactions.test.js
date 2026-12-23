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
    run(point === 'rollback' ? ['rollback'] : ['install', '--skill', 'panda-git'], 88, {
      NODE_OPTIONS: '--require=' + hook,
    });
    assert.match(run(['doctor'], 1), point === 'before' ? /Interrupted/ : /cleanup pending/);
    run(['update'], 1);
    assert.ok(fs.existsSync(path.join(dest, '.panda-suite-transaction')));
  });
}

test('abort between backup and staged rename retains the journal and moved bytes', (t) => {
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
