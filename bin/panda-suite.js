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
    doctor: [],
    rollback: ['dry-run'],
  };
  if (!Object.hasOwn(allowed, command)) throw Error('Expected a command. Use --help for usage.');
  const options = {
    command,
    names: [],
    destination: path.join(command === 'init' ? process.cwd() : os.homedir(), '.agents', 'skills'),
  };
  const seen = new Set();
  while (args.length) {
    const arg = args.shift(),
      key = arg.slice(2);
    if (
      !arg.startsWith('--') ||
      !['destination', ...allowed[command]].includes(key) ||
      (key !== 'skill' && seen.has(key))
    )
      throw Error('Unknown or repeated option: ' + arg);
    seen.add(key);
    if (['all', 'yes', 'dry-run', 'non-interactive'].includes(key)) {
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
  if (options.yes && options.nonInteractive) throw Error('Choose one unattended mode');
  return { ...options, fixedProfile: seen.has('profile'), fixedDestination: seen.has('destination') };
}
async function main() {
  const args = process.argv.slice(2);
  const options = parse([...args]);
  if (options.help)
    return console.log(`Usage: panda-suite <command> [--destination PATH]
  init [--profile NAME] [--stub AGENTS.md|CLAUDE.md] [--yes|--non-interactive] [--dry-run]
  install (--all | --skill NAME ... | --profile NAME) [--dry-run]
  update [--profile NAME] [--dry-run]
  doctor
  rollback [--dry-run]`);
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
  console.error('panda-suite: ' + error.message);
  process.exitCode = 1;
});
