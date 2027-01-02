const test = require('node:test'),
  assert = require('node:assert/strict');
const fs = require('node:fs'),
  path = require('node:path'),
  os = require('node:os');
const { execFileSync, spawnSync } = require('node:child_process');
test('offline packed CLI validates without a system Python', (t) => {
  const tmp = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'validator-')));
  t.after(() => fs.rmSync(tmp, { recursive: true, force: true }));
  const env = { HOME: tmp, PATH: '/no-system-tools' };
  const [pack] = JSON.parse(
    execFileSync('npm', [
      'pack',
      '--offline',
      '--ignore-scripts',
      '--json',
      '--pack-destination',
      tmp,
    ]),
  );
  execFileSync('tar', ['-xf', path.join(tmp, pack.filename), '-C', tmp]);
  const cli = path.join(tmp, 'package/bin/panda-suite.js');
  let report;
  function run(args, exit) {
    const r = spawnSync(process.execPath, [cli, 'validate', ...args, '--root', tmp, '--json'], {
      cwd: tmp,
      env,
      encoding: 'utf8',
    });
    assert.equal(r.status, exit, r.stdout + r.stderr);
    report = JSON.parse(r.stdout);
    return report.status;
  }
  const plan = ['plan', 'plan.md'];
  assert.equal(run(plan, 2), 'unavailable');
  execFileSync(
    process.execPath,
    [cli, 'install', '--profile', 'core', '--destination', path.join(tmp, 'installed')],
    { cwd: tmp, env },
  );
  if (!process.env.PANDA_VALIDATOR_BUILD) {
    assert.notEqual(process.env.PANDA_VALIDATOR_REQUIRED, '1', 'PANDA_VALIDATOR_BUILD is required');
    t.diagnostic('No packaged runtime supplied. Only absent-component and Node-only checks ran.');
    return;
  }
  const bundle = path.join(
    tmp,
    '.panda-suite',
    'validators',
    require('../package.json').version,
    process.platform + '-' + process.arch,
  );
  fs.cpSync(process.env.PANDA_VALIDATOR_BUILD, bundle, { recursive: true });
  const doctor = () =>
    JSON.parse(
      execFileSync(
        process.execPath,
        [cli, 'doctor', '--destination', path.join(tmp, 'installed'), '--json'],
        { cwd: tmp, env, encoding: 'utf8' },
      ),
    ).data.validator;
  assert.deepEqual(doctor().artifacts, { plan: [1, 2], worker: [1, 2], checkpoint: [1] });
  assert.equal(doctor().operational, 'untested');
  function probe(exit) {
    const r = spawnSync(
      process.execPath,
      [cli, 'doctor', '--probe-validator', '--destination', path.join(tmp, 'installed'), '--json'],
      { cwd: tmp, env, encoding: 'utf8' },
    );
    assert.equal(r.status, exit, r.stdout + r.stderr);
    return JSON.parse(r.stdout).data.validator;
  }
  const write = (name, data) =>
    fs.writeFileSync(path.join(tmp, name), typeof data === 'string' ? data : JSON.stringify(data));
  write('scripts.py', 'raise Exception("must not load")');
  for (const name of ['json.py', 'yaml.py', 'jsonschema.py'])
    write(name, 'open("untrusted", "w")\nraise Exception("must not load")');
  const ready = probe(0);
  assert.equal(ready.operational, 'ready');
  assert.equal(ready.version, require('../package.json').version);
  assert.equal(ready.platform, process.platform + '-' + process.arch);
  assert.match(ready.readerDigest, /^[a-f0-9]{64}$/);
  // Dependencies are outside the reader digest, so only running them shows a fault.
  const schema = path.join(bundle, 'deps/jsonschema/__init__.py');
  const attrs = path.join(bundle, 'deps/attr/__init__.py');
  for (const [file, change] of [
    [attrs, null],
    [schema, (text) => 'print("noise")\n' + text],
    [schema, (text) => text + '\nDraft202012Validator.iter_errors = lambda *a, **k: iter(())\nDraft202012Validator.is_valid = lambda *a, **k: True\n'],
    [schema, (text) => text + '\nDraft202012Validator.is_valid = lambda *a, **k: False\n'],
  ]) {
    const original = fs.readFileSync(file, 'utf8');
    if (change) fs.writeFileSync(file, change(original));
    else fs.unlinkSync(file);
    assert.equal(doctor().available, true);
    const broken = probe(2);
    assert.equal(broken.operational, 'failed');
    assert.match(broken.reason, /manual checks/);
    fs.writeFileSync(file, original);
  }
  assert.equal(probe(0).operational, 'ready');
  write('plan.md', 'ordinary');
  assert.equal(run(plan, 0), 'legacy_sequential');
  assert.equal(run(['plan', 'absent'], 2), 'error');
  assert.equal(run(['plan', '../absent'], 1), 'invalid');
  write('plan.md', '## Task graph\ninvalid');
  assert.equal(run(plan, 1), 'invalid');
  const graph = require('./fixtures/plans/diamond.json');
  const md =
    graph.tasks
      .map((t) => '- [ ] ' + t.id + ' — ' + t.title + '\n  ' + t.acceptance[0])
      .join('\n') +
    '\n## Task graph\n```json\n' +
    JSON.stringify(graph) +
    '\n```';
  write('plan.md', md.replace('Check a', 'Check another'));
  assert.equal(run(plan, 1), 'invalid');
  assert.equal(report.diagnostics[0].task, 'T1');
  assert.match(report.diagnostics[0].message, /checkbox title/);
  write('plan.md', md.replace('"verify_cmd":"check a"', '"verify_cmd":null'));
  assert.equal(run(plan, 1), 'invalid');
  assert.equal(report.diagnostics[0].task, 'T1');
  assert.match(report.diagnostics[0].message, /Manual action/);
  write('plan.md', md);
  assert.equal(run(plan, 0), 'ok');
  fs.mkdirSync(path.join(tmp, 'nested'));
  write('nested/plan.md', md);
  assert.equal(run(['plan', 'nested/plan.md'], 0), 'ok');
  const snapshot = {
    ...require('./fixtures/checkpoints/partial.json'),
    snapshot_id: 'snapshot',
    plan_hash: require('node:crypto').createHash('sha256').update(md).digest('hex'),
  };
  const checkpoint = ['checkpoint', 'state.json', '--plan', 'plan.md'];
  write('state.json', snapshot);
  assert.equal(run(checkpoint, 0), 'ok');
  fs.symlinkSync(tmp, path.join(tmp, 'src'));
  assert.equal(run(['plan', 'nested/plan.md'], 1), 'invalid');
  assert.equal(run(checkpoint, 1), 'invalid');
  fs.unlinkSync(path.join(tmp, 'src'));
  write('state.json', { ...snapshot, plan_hash: '0'.repeat(64) });
  assert.equal(run(checkpoint, 1), 'invalid');
  const worker = ['worker', 'brief.json', '--parent', 'parent.json'];
  const brief = JSON.parse(
    fs.readFileSync('contracts/worker-contract.md', 'utf8').split('```json')[1].split('```')[0],
  );
  write('parent.json', { ...brief, step_worker: false, final_reviewer: false });
  write('brief.json', brief);
  assert.equal(run(worker, 0), 'ok');
  write('brief.json', JSON.stringify(brief).padEnd(2000));
  assert.equal(run(worker, 0), 'ok');
  write('brief.json', JSON.stringify(brief).padEnd(2001));
  assert.equal(run(worker, 1), 'invalid');
  write('brief.json', { ...brief, access: 'write', owns_paths: brief.read_paths });
  assert.equal(run(worker, 1), 'invalid');
  // Run the checkout reader with the fixture's isolated interpreter and dependencies.
  // The consumer still sees only the packed CLI and an empty executable search path.
  function parity(args, expected) {
    const source = JSON.parse(
      execFileSync(
        path.join(bundle, 'bin/python3.12'),
        [
          '-I',
          '-S',
          '-B',
          '-c',
          'import sys,runpy; sys.path[:0]=sys.argv[1:3]; sys.argv=sys.argv[3:]; runpy.run_path(sys.argv[0],run_name="__main__")',
          path.join(bundle, 'deps'),
          process.cwd(),
          path.resolve('validator/run.py'),
          args[0],
          tmp,
          args[1],
          args[3] ?? '',
          ...(args[5] === undefined ? [] : [args[5]]),
        ],
        { cwd: bundle, env, encoding: 'utf8' },
      ),
    );
    assert.equal(source.status, expected);
    assert.equal(run(args, { ok: 0, invalid: 1 }[expected] ?? 2), source.status);
    assert.deepEqual(report.data, source.data);
    if (source.diagnostics.length) assert.deepEqual(report.diagnostics, source.diagnostics);
  }
  const duplicate = (obj) => '{"schema_version":1,' + JSON.stringify(obj).slice(1);
  const hash = (value) => require('node:crypto').createHash('sha256').update(value).digest('hex');
  const v2 = require('./fixtures/plans/diamond-v2.json');
  const review = require('./fixtures/workers/review.json');
  for (const [g, b] of [
    [graph, brief],
    [v2, review],
  ]) {
    const text =
      g.tasks
        .map((task) => '- [ ] ' + task.id + ' — ' + task.title + '\n  ' + task.acceptance.join(' '))
        .join('\n') +
      '\n## Task graph\n```json\n' +
      JSON.stringify(g) +
      '\n```';
    write('plan.md', text.replace(JSON.stringify(g), duplicate(g)));
    parity(plan, 'invalid');
    write('plan.md', text);
    parity(plan, 'ok');
    if (g === v2) {
      const manual = structuredClone(g);
      manual.tasks[0].verify_cmd = null;
      manual.tasks[0].acceptance_check = {
        kind: 'manual',
        action: 'Read the receipt',
        expected: 'ID matches',
      };
      const manualText = text
        .replace(JSON.stringify(g), JSON.stringify(manual))
        .replace(
          '  A1\n',
          '  A1\n  Manual action: Read the receipt\n  Manual expected: ID matches\n',
        );
      write('plan.md', manualText);
      parity(plan, 'ok');
      write('plan.md', manualText.replace('Manual expected: ID matches', 'Manual expected: Paid'));
      parity(plan, 'invalid');
      write('plan.md', text);
    }
    const parent = {
      access: 'read-only',
      read_paths: ['src'],
      owns_paths: [],
      max_tokens: 4000,
      max_turns: 8,
      step_worker: false,
      final_reviewer: true,
    };
    if (g === v2) {
      Object.assign(parent, {
        project_roles: require('./fixtures/roles/project.json').roles,
        user_roles: require('./fixtures/roles/user.json').roles,
        host_controls: { reasoning: ['unlimited'] },
      });
    }
    write('parent.json', parent);
    const first = g.tasks[0];
    const taskBrief =
      g === v2
        ? {
            ...b,
            goal: first.title,
            done_check: first.acceptance[0] + ' passes',
            read_paths: first.owns_paths,
            file_pointers: ['src/a/receipt.json'],
          }
        : b;
    write('brief.json', duplicate(taskBrief));
    parity(worker, 'invalid');
    write('brief.json', { ...taskBrief, max_tokens: 4001 });
    parity(worker, 'invalid');
    write('brief.json', { ...taskBrief, access: 'write', owns_paths: first.owns_paths });
    parity(worker, 'invalid');
    write('brief.json', JSON.stringify(taskBrief).padEnd(2001));
    parity(worker, 'invalid');
    write('brief.json', JSON.stringify(taskBrief).padEnd(1401));
    parity(worker, 'ok');
    assert.equal(report.diagnostics[0].code, 'BRIEF_BUDGET');
    write('brief.json', taskBrief);
    parity(worker, 'ok');
    if (g === v2) {
      assert.equal(report.data.role, 'review');
      assert.equal(report.data.source, 'user');
      assert.deepEqual(report.data.effective, { reasoning: 'unlimited', model: null });
      assert.match(report.data.reasons.model, /host default/);
      assert.equal(report.data.max_tokens, parent.max_tokens);
      write('parent.json', { ...parent, user_roles: { review: { reasoning: 'invalid' } } });
      parity(worker, 'invalid');
    }

    // The test owner supplies the observation. Never run commands from a plan.
    const file = 'src/a/receipt.json';
    fs.rmSync(path.join(tmp, file), { force: true });
    fs.mkdirSync(path.join(tmp, 'src/a'), { recursive: true });
    const receipt = JSON.stringify({ id: 'order-42' });
    write(file, receipt);
    assert.equal(JSON.parse(fs.readFileSync(path.join(tmp, file))).id, 'order-42');
    const state = {
      ...snapshot,
      plan_hash: hash(text),
      completed: [first.id],
      modified_files: [{ path: file, kind: 'added', before: null, after: hash(receipt) }],
      evidence: [{ ...snapshot.evidence[0], task: first.id, location: file }],
    };
    write('state.json', duplicate(state));
    parity(checkpoint, 'invalid');
    write('state.json', state);
    parity(checkpoint, 'ok');
    write(file, '{}');
    parity(checkpoint, 'invalid');
    write(file, receipt);
    write('plan.md', text + '\n');
    parity(checkpoint, 'invalid');
    write('plan.md', text);
    parity(checkpoint, 'ok');
    if (g === v2) {
      const resumed = execFileSync(
        path.join(bundle, 'bin/python3.12'),
        [
          '-I',
          '-S',
          '-B',
          '-c',
          `
import sys, json
from pathlib import Path
sys.path[:0] = ["deps", "."]
from scripts.checkpoint import reconcile
from scripts.validate_plan_dag import parse_plan, frontier
root = Path(sys.argv[1])
graph = parse_plan((root / "plan.md").read_text(), root=root)
record = json.loads((root / "state.json").read_text())
current = dict(graph=graph, project_verified=True, scope_verified=True, passes=["A"],
               base_revision=None, decisions=[], plan_hash=sys.argv[2],
               modified_files=json.loads(sys.argv[3]))
pending, reopened, blocked = reconcile(record, current)
done = set(record["completed"]) - set(reopened)
print(json.dumps([frontier(graph, done, [], blocked, 2),
                  reconcile(record, dict(current, passes=[]))[1]]))
`,
          tmp,
          hash(text),
          JSON.stringify(state.modified_files),
        ],
        { cwd: bundle, env, encoding: 'utf8' },
      );
      assert.deepEqual(JSON.parse(resumed), [['B', 'C'], ['A']]);
    }
  }
  // The source reader and the packed CLI must reach the same decision on one binding.
  const planText = (g) =>
    g.tasks
      .map((task) => '- [ ] ' + task.id + ' — ' + task.title + '\n  ' + task.acceptance.join(' '))
      .join('\n') +
    '\n## Task graph\n```json\n' +
    JSON.stringify(g) +
    '\n```';
  const claim = (g, text, completed, extra = {}) => ({
    ...snapshot,
    plan_hash: hash(text),
    completed,
    modified_files: [],
    evidence: completed.flatMap((task) =>
      [
        ...g.tasks.find((t) => t.id === task).acceptance,
        ...(extra.joint_tasks?.includes(task) ? ['integration'] : []),
      ].map((criterion) => ({ ...snapshot.evidence[0], task, criterion, revision: 'joint' })),
    ),
    ...extra,
  });
  const joint = ['A', 'B', 'C'];
  const bound = [...checkpoint, '--bindings', 'bindings.json'];
  const context = (text, aliases, extra = {}) => ({
    schema_version: 1,
    plan_hash: hash(text),
    aliases,
    ...extra,
  });
  const code = () => report.diagnostics[0]?.code;
  for (const handle of ['alias:store', 'service:store']) {
    const g = structuredClone(v2);
    g.tasks[2].shared_mutable_state = [handle];
    const text = planText(g);
    write('plan.md', text);
    for (const record of [
      claim(g, text, joint, { joint_tasks: ['B', 'C'] }),
      claim(g, text, ['A'], { in_progress: ['B', 'C'] }),
    ]) {
      write('state.json', record);
      write('bindings.json', context(text, { [handle]: 'db:shipping' }));
      parity(bound, 'ok');
      write('bindings.json', context(text, { [handle]: 'database:Billing' }));
      parity(bound, 'invalid');
      if (handle === 'service:store') {
        parity(checkpoint, 'ok'); // A literal name needs no file.
        continue;
      }
      const before = fs.readFileSync(path.join(tmp, 'state.json'), 'utf8');
      parity(checkpoint, 'unavailable');
      assert.equal(code(), 'BINDINGS_REQUIRED');
      for (const aliases of [{}, { 'alias:other': 'db:shipping' }, { [handle]: 'alias:later' }]) {
        write('bindings.json', context(text, aliases));
        parity(bound, 'unavailable');
        assert.equal(code(), 'BINDINGS_REQUIRED');
      }
      // Another defect is never hidden behind a missing binding.
      write('state.json', { ...record, plan_hash: '0'.repeat(64) });
      parity(checkpoint, 'invalid');
      assert.equal(fs.readFileSync(path.join(tmp, 'plan.md'), 'utf8'), text);
      write('state.json', record);
      assert.equal(fs.readFileSync(path.join(tmp, 'state.json'), 'utf8'), before);
    }
    for (const alone of [
      claim(g, text, []),
      claim(g, text, ['A'], { in_progress: ['C'] }),
      claim(g, text, ['A', 'C']),
    ]) {
      write('state.json', alone);
      parity(checkpoint, 'ok');
    }
    write('state.json', claim(g, text, joint, { joint_tasks: ['B', 'C'] }));
    const good = { [handle]: 'db:shipping' };
    write('bindings.json', context(text, good));
    parity(bound, 'ok');
    const files = () =>
      fs.readdirSync(tmp).map((name) => [name, fs.statSync(path.join(tmp, name)).mtimeMs]);
    for (const bad of [
      context(text, good, { plan_hash: '0'.repeat(64) }),
      context(text, good, { plan_hash: hash(text).toUpperCase() }),
      context(text, good, { schema_version: 2 }),
      context(text, good, { schema_version: true }),
      context(text, good, { schema_version: 1.5 }),
      context(text, good, { command: 'touch untrusted' }),
      { schema_version: 1, aliases: good },
      context(text, null),
      context(text, [handle]),
      context(text, { [handle]: null }),
      context(text, { [handle]: '' }),
      context(text, { ...good, '': 'db:x' }),
      context(text, { ...good, 'cache:a': 'cache:b', 'cache:b': 'cache:a' }),
      context(text, { ...good, 'database:x': 'db:y', 'db:X': 'db:z' }),
      JSON.stringify(context(text, good)).replace('"aliases":{', '"aliases":{"' + handle + '":"db:x",'),
      '[]',
      'not json',
    ]) {
      write('bindings.json', bad);
      const seen = files();
      parity(bound, 'invalid');
      assert.deepEqual(files(), seen);
    }
    const named = (file) => [...checkpoint, '--bindings', file];
    write('bindings.json', context(text, good));
    fs.symlinkSync(path.join(tmp, 'bindings.json'), path.join(tmp, 'linked.json'));
    for (const file of ['../bindings.json', path.join(tmp, 'bindings.json'), 'linked.json', 'nested'])
      parity(named(file), 'invalid');
    fs.unlinkSync(path.join(tmp, 'linked.json'));
    parity(named('absent.json'), 'error');
    assert.equal(code() ?? 'IO_ERROR', 'IO_ERROR');
    // A corrupt plan is reported before any question about bindings.
    write('plan.md', text.replace('"schema_version":2', '"schema_version":2,"schema_version":2'));
    parity(checkpoint, 'invalid');
    parity(named('absent.json'), 'invalid');
  }
  const v1Text = planText(graph);
  write('plan.md', v1Text);
  write('state.json', claim(graph, v1Text, ['T1']));
  parity(checkpoint, 'ok');
  write('bindings.json', context(v1Text, {}));
  parity(bound, 'error');
  assert.equal(code(), 'USAGE');

  const metadata = JSON.parse(fs.readFileSync(path.join(bundle, 'runtime.json')));
  for (const change of [{ platform: 'wrong' }, { version: '0.0.0' }, { readers: null }, { dependencies: {} }]) {
    fs.writeFileSync(path.join(bundle, 'runtime.json'), JSON.stringify({ ...metadata, ...change }));
    assert.equal(run(plan, 2), 'unavailable');
    assert.equal(probe(2).operational, 'unavailable');
  }
  fs.writeFileSync(path.join(bundle, 'runtime.json'), JSON.stringify(metadata));
  for (const name of ['scripts/worker_roles.py', 'tests/schemas/plan-v2.schema.json']) {
    const file = path.join(bundle, name);
    const contents = fs.readFileSync(file);
    fs.unlinkSync(file);
    assert.equal(run(plan, 2), 'unavailable');
    assert.equal(doctor().available, false);
    fs.writeFileSync(file, '# stale');
    assert.equal(run(plan, 2), 'unavailable');
    fs.writeFileSync(file, contents);
    assert.equal(run(plan, 0), 'ok');
  }
  assert(!fs.existsSync(path.join(tmp, 'untrusted')));
  fs.writeFileSync(path.join(bundle, 'runtime.json'), '{}');
  assert.equal(run(plan, 2), 'unavailable');
  t.diagnostic('PANDA_VALIDATOR_EXERCISED ' + process.platform + '-' + process.arch);
});
