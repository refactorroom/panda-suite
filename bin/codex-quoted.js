'use strict';

// Codex supplies prompt text here, not authenticated picker provenance.
// This filter may stop submission. It never selects a skill or grants access.
const names = 'panda-(?:clean|correct|craft|examine|lead|red|release|setup|verify-bootstrap)';
const selector = '(?:panda-suite:)?' + names;
const protectedToken = new RegExp('\\$' + selector + '(?![\\w-])', 'gi');
const protectedPackage = new RegExp('^' + selector + '$', 'i');
const entryPath = new RegExp('(?:^|[^\\w.-])\\.(?:agents|codex)/skills/' + names + '/SKILL\\.md(?![\\w.-])', 'i');
const blocked = {
  decision: 'block',
  reason: 'For discussion, omit the dollar sign before a protected Panda name. For direct use, start with one unquoted selector.',
};

function beforeTool({tool_name: tool, tool_input: input}) {
  if (tool === 'skillsread') {
    if (!protectedPackage.test(input?.package)) return {};
    // The picker supplies the entry body. Keep ordinary supporting resources available.
    const resource = input.resource;
    if (typeof resource === 'string' &&
        /^(?:(?:references|scripts|assets|schemas|agents)\/[\w./-]+|README\.md)$/.test(resource) &&
        !resource.split('/').includes('..')) return {};
  } else if (tool === 'Bash') {
    // A literal path check, not a shell interpreter or filesystem sandbox.
    const command = input?.command;
    if (typeof command !== 'string') return {};
    const literal = command.replace(/['"]/g, '').replace(/\/+(?:\.\/+)*/g, '/');
    if (!entryPath.test(literal)) return {};
  } else return {};
  return {hookSpecificOutput: {
    hookEventName: 'PreToolUse',
    permissionDecision: 'deny',
    permissionDecisionReason: 'Use the explicit Panda picker to load this protected skill.',
  }};
}

function check(event) {
  if (event?.hook_event_name === 'PreToolUse') return beforeTool(event);
  if (event?.hook_event_name !== 'UserPromptSubmit' || typeof event.prompt !== 'string') {
    return blocked;
  }
  const prompt = event.prompt;
  for (const match of prompt.matchAll(protectedToken)) {
    if (match.index !== 0 || match[0] !== match[0].toLowerCase() ||
        (prompt.length > match[0].length && !/\s/.test(prompt[match[0].length]))) {
      return blocked;
    }
  }
  return {};
}

function config(script = __filename) {
  const quote = (path) => "'" + path.replaceAll("'", "'\\''") + "'";
  const command = [process.execPath, script].map(quote).join(' ');
  const hooks = [{ type: 'command', command }];
  return { hooks: {
    UserPromptSubmit: [{ hooks }],
    PreToolUse: ['Bash', 'skillsread'].map((matcher) => ({ matcher, hooks })),
  } };
}

if (require.main === module) {
  let result = blocked;
  if (process.argv.length === 3 && process.argv[2] === '--print-config') {
    result = config();
  } else if (process.argv.length === 2) {
    try {
      result = check(JSON.parse(require('node:fs').readFileSync(0, 'utf8')));
    } catch {
      // Keep malformed input out of stderr and model context.
    }
  }
  console.log(JSON.stringify(result));
}

module.exports = check;
module.exports.config = config;
