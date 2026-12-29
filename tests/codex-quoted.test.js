const test = require('node:test');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const hook = require('../bin/codex-quoted');
const script = require.resolve('../bin/codex-quoted');
const catalog = require('../bin/public-catalog.json');
const protectedNames = Object.keys(catalog).filter((n) => catalog[n].mode === 'user-only');
const submit = (prompt) => hook({ hook_event_name: 'UserPromptSubmit', prompt });

test('quoted selectors and ambiguous mentions block before submission', () => {
  assert.equal(protectedNames.length, 9);
  for (const name of protectedNames) {
    for (const selector of ['$' + name, '$panda-suite:' + name]) {
      for (const prompt of ['`' + selector + '`', '"' + selector + '"', '“' + selector + '”',
        'Explain ' + selector, '> ' + selector, 'handoff:\n' + selector, '[' + selector + '](file)',
        selector + ' and $panda-clean', selector + '"', selector.toUpperCase()]) {
        assert.equal(submit(prompt).decision, 'block', prompt);
      }
      assert.deepEqual(submit(selector), {});
      assert.deepEqual(submit(selector + '  Preview only'), {});
    }
  }
});

test('ordinary prose, eligible and distinct names stay unchanged', () => {
  for (const text of ['clean a cache', 'panda-red', '$panda-cleaner', 'Discuss $panda-setup-guide',
    'Explain $panda-red_team', ...Object.keys(catalog).filter((n) => !protectedNames.includes(n)).map(n => '$' + n)]) {
    assert.deepEqual(submit(text), {});
  }
});

test('command emits constant redacted decisions and an opt-in hook entry', () => {
  for (const input of ['{', '{}', JSON.stringify({hook_event_name:'UserPromptSubmit',prompt:'private $panda-clean'})]) {
    const output = execFileSync(process.execPath, [script], {input, encoding:'utf8'});
    assert.equal(JSON.parse(output).decision, 'block');
    assert.ok(!output.includes('private'));
  }
  const config = JSON.parse(execFileSync(process.execPath, [script, '--print-config']));
  const [entry] = config.hooks.UserPromptSubmit[0].hooks;
  assert.equal(entry.type, 'command');
  assert.deepEqual(config.hooks.PreToolUse, ['Bash', 'skillsread'].map(
    (matcher) => ({matcher, hooks: [entry]})));
  assert.deepEqual(JSON.parse(execFileSync('/bin/sh', ['-c', entry.command], {
    input: JSON.stringify({hook_event_name:'UserPromptSubmit',prompt:'$panda-clean  Preview'}),
  })), {});
});

test('pre-tool guard separates protected entry files from eligible skills and references', () => {
  const before = (tool_name, tool_input) => hook({hook_event_name: 'PreToolUse', tool_name, tool_input});
  for (const name of protectedNames) {
    for (const result of [
      before('skillsread', {package: name}),
      before('skillsread', {package: 'panda-suite:' + name, resource: './SKILL.md'}),
      before('skillsread', {package: name, resource: 'references/../SKILL.md'}),
      before('Bash', {command: "cat '/my repo/.agents/skills/" + name + "/SKILL.md'"}),
      before('Bash', {command: 'cat <.agents/skills/' + name + '/SKILL.md'}),
      before('Bash', {command: 'cat<".codex/skills/' + name + '/SKILL.md"'}),
      before('Bash', {command: 'head -n 1 .agents/skills/' + name + '/SKILL.md'}),
    ]) {
      assert.equal(result.hookSpecificOutput.permissionDecision, 'deny');
      assert.equal(result.hookSpecificOutput.hookEventName, 'PreToolUse');
      assert.ok(!JSON.stringify(result).includes('/my repo'));
    }
    assert.deepEqual(before('skillsread', {package: name, resource:'references/guide.md'}), {});
    assert.deepEqual(before('Bash', {command: 'cat .agents/skills/' + name + '/references/guide.md'}), {});
  }
  assert.deepEqual(before('skillsread', {package:'panda-write'}), {});
  assert.deepEqual(before('Bash', {command:'cat .agents/skills/panda-execute/SKILL.md'}), {});
  assert.deepEqual(before('Bash', {command:'cat .agents/skills/panda-clean/SKILL.md.bak'}), {});
  assert.deepEqual(before('Bash', {command:'git status'}), {});
  assert.deepEqual(before('Other', {}), {});
});
