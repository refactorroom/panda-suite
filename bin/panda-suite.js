#!/usr/bin/env node
'use strict';
const path = require('node:path');
const os = require('node:os');

function parse(args) {
  if (args.length === 1 && ['--help', '-h'].includes(args[0])) return { help: true };
  const command = args.shift();
  const allowed = {
    install: ['all', 'skill', 'profile', 'dry-run'],
    update: ['profile', 'dry-run'],
    init: ['profile', 'yes', 'non-interactive', 'stub', 'dry-run'],
    doctor: ['json'],
    profiles: ['json'],
    explain: ['json'],
    validate: ['root', 'plan', 'parent', 'json'],
    rollback: ['dry-run'],
  };
  if (!Object.hasOwn(allowed, command)) throw Error('Expected a command. Use --help for usage.');
  const options = {
    command,
    names: [],
    destination: path.join(command === 'init' ? process.cwd() : os.homedir(), '.agents', 'skills'),
  };
  if (command === 'profiles' && args.shift() !== 'list') throw Error('Expected profiles list');
  if (command === 'explain') {
    options.name = args.shift();
    if (!options.name || options.name.startsWith('-')) throw Error('Expected a skill name');
  }
  if (command === 'validate') {
    options.kind = args.shift();
    options.file = args.shift();
    if (
      !['plan', 'checkpoint', 'worker'].includes(options.kind) ||
      !options.file ||
      options.file.startsWith('-')
    )
      throw Error('Expected an artifact');
  }
  const seen = new Set();
  while (args.length) {
    const arg = args.shift(),
      key = arg.slice(2);
    if (
      !arg.startsWith('--') ||
      (key === 'destination' && ['profiles', 'validate'].includes(command)) ||
      !['destination', ...allowed[command]].includes(key) ||
      (key !== 'skill' && seen.has(key))
    )
      throw Error('Unknown or repeated option: ' + arg);
    seen.add(key);
    if (['json', 'all', 'yes', 'dry-run', 'non-interactive'].includes(key)) {
      options[key.replace(/-([a-z])/g, (_, letter) => letter.toUpperCase())] = true;
    } else {
      const value = args.shift();
      if (!value || value.startsWith('--')) throw Error(arg + ' requires a value');
      if (key === 'skill') options.names.push(value);
      else options[key] = key === 'destination' ? path.resolve(value) : value;
    }
  }
  if (
    command === 'install' &&
    [options.all, options.names.length, options.profile].filter(Boolean).length !== 1
  ) {
    throw Error('Select exactly one of --all, --skill or --profile');
  }
  if (
    command === 'validate' &&
    (!options.root ||
      !path.isAbsolute(options.root) ||
      seen.has('plan') !== (options.kind === 'checkpoint') ||
      seen.has('parent') !== (options.kind === 'worker'))
  )
    throw Error('Expected absolute root and matching context');
  if (options.yes && options.nonInteractive) throw Error('Choose one unattended mode');
  return {
    ...options,
    fixedProfile: seen.has('profile'),
    fixedDestination: seen.has('destination'),
  };
}
async function main() {
  const args = process.argv.slice(2);
  const options = parse([...args]);
  if (options.help)
    return console.log(`Usage: panda-suite <command> [--destination PATH]
  init [--profile NAME] [--stub AGENTS.md|CLAUDE.md] [--yes|--non-interactive] [--dry-run]
  install (--all | --skill NAME ... | --profile NAME) [--dry-run]
  update [--profile NAME] [--dry-run]
  doctor [--json]
  profiles list [--json]
  explain NAME [--json]
  validate (plan FILE | checkpoint FILE --plan PLAN | worker FILE --parent PARENT) --root ROOT [--json]
  rollback [--dry-run]`);
  if (['profiles', 'explain', 'validate'].includes(options.command) || options.json) {
    const api = require('./diagnostics');
    const result =
      options.command === 'validate'
        ? require('./validator').validate(options)
        : require('./inspect').inspect(options);
    return api.print(options, result);
  }
  if (options.command === 'init') return require('./bootstrap').init(options);
  if (['install', 'update'].includes(options.command) && !options.dryRun) {
    const update = require('./update-notice.js');
    const result = await update.checkForUpdate({
      interactive: Boolean(
        process.stdin.isTTY &&
        process.stderr.isTTY &&
        !process.env.CI &&
        !process.env.PANDA_SUITE_SKIP_UPDATE_CHECK,
      ),
      current: require('../package.json').version,
      args,
      latest: update.latestVersion,
      ask: update.ask,
      launch: update.launch,
    });
    if (result !== null) {
      process.exitCode = result;
      return;
    }
  }
  require('./operations').run(options);
}
main().catch((error) => {
  const [command, ...args] = process.argv.slice(2);
  if (args.includes('--json') || ['profiles', 'validate', 'explain'].includes(command)) {
    const api = require('./diagnostics');
    return api.print(
      { command, json: args.includes('--json') },
      api.failure(
        'error',
        error.code ? 'IO_ERROR' : 'USAGE',
        error.code ? 'Cannot read required inputs.' : 'Invalid command or options. See --help.',
      ),
    );
  }
  console.error('panda-suite: ' + error.message);
  process.exitCode = 1;
});
