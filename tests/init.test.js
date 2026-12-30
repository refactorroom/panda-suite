const test = require('node:test'),
  assert = require('node:assert/strict');
const fs = require('node:fs'),
  path = require('node:path');
const fixture = require('./cli-fixture');
test('dry run and unattended bootstrap preserve stubs and unrelated selections', (t) => {
  const { run, cwd, dest, read, state } = fixture(t);
  for (const name of [
    'go.mod',
    'bun.lock',
    'tsconfig.json',
    'Cargo.toml',
    'app.csproj',
    'Dockerfile',
    'pyproject.toml',
    'AGENTS.md',
  ]) {
    fs.writeFileSync(path.join(cwd, name), 'keep');
  }
  fs.mkdirSync(path.join(cwd, '.github/workflows'), { recursive: true });
  const preview = run(['init', '--dry-run', '--stub', 'AGENTS.md']);
  for (const name of [
    'Go',
    'Bun',
    'TypeScript',
    'Rust',
    '.NET',
    'Docker',
    'Python',
    'AGENTS.md',
    'GitHub Actions',
  ])
    assert.ok(preview.includes(name));
  assert.ok(!fs.existsSync(dest));
  run(['init', '--non-interactive', '--stub', 'AGENTS.md']);
  assert.equal(fs.readFileSync(path.join(cwd, 'AGENTS.md'), 'utf8'), 'keep');
  assert.equal(Object.keys(read().skills).length, 8);
  const before = fs.readFileSync(state);
  run(['update', '--profile', 'core']);
  assert.deepEqual(fs.readFileSync(state), before);
  run(['update', '--profile', 'docs-brand']);
  assert.equal(Object.keys(read().skills).length, 12);
  run(['rollback']);
  assert.equal(Object.keys(read().skills).length, 8);
  run(['rollback'], 1);
});
test('invalid selectors, no writes or network on preview', (t) => {
  const { run, dest } = fixture(t);
  run(['install', '--all', '--profile', 'core'], 1);
  run(['init', '--yes', '--non-interactive'], 1);
  run(['init', '--profile', 'missing'], 1);
  run(['install', '--profile', 'full', '--dry-run']);
  assert.equal(fs.existsSync(path.join(dest, '.panda-suite-lock')), false);
});

test('failure creating an authorized stub leaves the successful installation intact', (t) => {
  const { run, cwd, read } = fixture(t);
  const hook = path.join(cwd, 'stub.cjs');
  fs.writeFileSync(
    hook,
    `const fs=require('fs'),write=fs.writeFileSync;
  fs.writeFileSync=(file,...args)=>{
    if(typeof file==='string' && file.endsWith('/CLAUDE.md')) throw Error('injected failure');
    return write(file,...args);
  }`,
  );
  assert.match(
    run(['init', '--yes', '--stub', 'CLAUDE.md'], 1, { NODE_OPTIONS: '--require=' + hook }),
    /Stub creation failed/,
  );
  assert.equal(Object.keys(read().skills).length, 8);
});

test('classify declared packages without counting samples or prose', (t) => {
  const { cwd } = fixture(t);
  for (const dir of [
    'tests/fixtures/app',
    'examples/demo',
    '.pytest_cache',
    'packages/real',
    'packages/bad',
  ])
    fs.mkdirSync(path.join(cwd, dir), { recursive: true });
  fs.writeFileSync(
    path.join(cwd, 'package.json'),
    JSON.stringify({
      workspaces: { packages: ['packages/*', 'examples/demo'] },
      description: 'jest',
    }),
  );
  for (const dir of ['tests/fixtures/app', 'packages/real', 'examples/demo', '.pytest_cache'])
    fs.writeFileSync(
      path.join(cwd, dir, 'package.json'),
      JSON.stringify({ devDependencies: { vitest: '1' } }),
    );
  fs.writeFileSync(path.join(cwd, 'packages/bad/package.json'), '{');
  fs.symlinkSync(cwd, path.join(cwd, 'packages/link'));
  const { observations, warnings } = require('../bin/bootstrap').detect(cwd);
  assert.deepEqual(
    observations.filter((x) => x.signal === 'vitest').map((x) => x.origin),
    ['workspace', 'workspace', 'incidental'],
  );
  assert(!observations.some((x) => x.signal === 'jest'));
  assert.equal(warnings.length, 1);
  assert.equal(observations.find((x) => x.path === 'packages/bad/package.json').unverified, true);
});

test('root packageManager detection reports a versioned declaration without running scripts', (t) => {
  const { cwd } = fixture(t);
  const pkg = path.join(cwd, 'package.json');
  const { detect } = require('../bin/bootstrap');
  for (const [value, count] of [['pnpm@9.1.0', 1], ['pnpm@', 0]]) {
    fs.writeFileSync(pkg, JSON.stringify({ packageManager: value, scripts: { test: 'touch injected' } }));
    const report = detect(cwd);
    const found = report.observations.filter((x) => x.signal === 'pnpm' && x.origin === 'root');
    assert.equal(found.length, count);
    assert(!JSON.stringify(report).includes('touch injected'));
    assert(!fs.existsSync(path.join(cwd, 'injected')));
  }
});
