#!/usr/bin/env node
'use strict';
const path = require('node:path');
const os = require('node:os');

function parse(args) {
  if (args.length === 1 && ['--help', '-h'].includes(args[0])) return { help: true };
  const command = args.shift();
  const allowed = {
    install: ['write-lock', 'all', 'skill', 'profile', 'dry-run'],
    update: ['repin', 'profile', 'dry-run'],
    init: [
      'project-config',
      'approve-config',
      ...require('./project-config').fields,
      'profile',
      'yes',
      'non-interactive',
      'no-codex-hook',
      'stub',
      'dry-run',
    ],
    doctor: ['json', 'adlc', 'probe-validator'],
    suggest: ['json'],
    profiles: ['json'],
    explain: ['json'],
    validate: ['root', 'plan', 'parent', 'bindings', 'json'],
    rollback: ['dry-run'],
  };
  if (!Object.hasOwn(allowed, command)) throw Error('Expected a command. Use --help for usage.');
  const options = {
    command,
    names: [],
    destination: path.join(command === 'init' ? process.cwd() : os.homedir(), '.agents', 'skills'),
  };
  if (command === 'profiles' && args.shift() !== 'list') throw Error('Expected profiles list');
  if (command === 'suggest') {
    options.goal = args.shift();
    if (!options.goal?.trim() || options.goal.startsWith('--')) throw Error('Expected a goal');
  }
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
    if (
      [
        'adlc',
        'probe-validator',
        'project-config',
        'json',
        'all',
        'write-lock',
        'repin',
        'yes',
        'dry-run',
        'non-interactive',
        'no-codex-hook',
      ].includes(key)
    ) {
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
    [options.all, options.names.length, options.profile].filter(Boolean).length > 1
  ) {
    throw Error('Select exactly one of --all, --skill or --profile');
  }
  if (
    command === 'validate' &&
    (!options.root ||
      !path.isAbsolute(options.root) ||
      seen.has('plan') !== (options.kind === 'checkpoint') ||
      seen.has('parent') !== (options.kind === 'worker') ||
      (seen.has('bindings') && options.kind !== 'checkpoint'))
  )
    throw Error('Expected absolute root and matching context');
  if (options.adlc && options.probeValidator)
    throw Error('Run the lifecycle and validator checks separately');
  if (options.yes && options.nonInteractive) throw Error('Choose one unattended mode');
  if (command === 'init') {
    if (
      !options.projectConfig &&
      ['approve-config', ...require('./project-config').fields].some((k) => seen.has(k))
    )
      throw Error('Settings require --project-config');
    if (
      seen.has('approve-config') &&
      (options.dryRun || !/^[a-f0-9]{64}$/.test(options['approve-config']))
    )
      throw Error('Expected a preview digest for apply only');
  }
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
  init [--no-codex-hook] [--profile NAME] [--stub AGENTS.md|CLAUDE.md] [--yes|--non-interactive] [--dry-run]
    [--project-config [--issue-tracker NAME] [--build CMD] [--test CMD] [--verify CMD]
      [--glossary-path FILE] [--adr-dir DIR] [--roles JSON] [--approve-config SHA256]]
  install [--all | --skill NAME ... | --profile NAME] [--write-lock] [--dry-run]
    Supply one selector unless replaying a project lock. Use an explicit project --destination.
  update [--profile NAME] [--repin] [--dry-run]
  doctor [--adlc | --probe-validator] [--json]
    Core includes Lead but lacks mandatory full lifecycle skills. Check --adlc before opting in.
    Before writing v2 artifacts, --probe-validator runs the installed validator once.
  suggest "<goal>" [--json]  Offline choices only. Lead requires explicit invocation.
  profiles list [--json]
  explain NAME [--json]
  validate (plan FILE | checkpoint FILE --plan PLAN [--bindings FILE] | worker FILE --parent PARENT) --root ROOT [--json]
  rollback [--dry-run]`);
  if (
    ['profiles', 'explain', 'validate', 'suggest'].includes(options.command) ||
    options.adlc ||
    options.probeValidator ||
    options.json
  ) {
    const api = require('./diagnostics');
    const result =
      options.command === 'validate'
        ? require('./validator').validate(options)
        : require('./inspect').inspect(options);
    return api.print(options, result);
  }
  if (options.command === 'init') return require('./bootstrap').init(options);
  if (['install', 'update'].includes(options.command)) {
    options.selection = require('./selection-lock').open(options);
    if (
      options.command === 'install' &&
      !options.all &&
      !options.profile &&
      !options.names.length &&
      !options.selection.pin
    )
      throw Error('Select exactly one of --all, --skill or --profile');
  }
  if (options.selection && !options.selection.active && !options.dryRun) {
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
      launch(version, forwarded) {
        require('./selection-lock').unchanged(options.selection);
        return update.launch(version, forwarded);
      },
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
  const probe = command === 'doctor' && args.includes('--probe-validator');
  if (args.includes('--json') || probe || ['profiles', 'validate', 'explain'].includes(command)) {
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
  process.exitCode = command === 'doctor' && error.code === 'PIN_UNAVAILABLE' ? 2 : 1;
});
