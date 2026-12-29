import { resolveTokens } from './resolve.mjs';
import { manifest, evaluate } from './evaluate.mjs';
import { loadContract, invalid, typed } from './contract.mjs';
const [mode, ...args] = process.argv.slice(2);
function main() {
  if (!['check', 'resolve', 'evaluate'].includes(mode))
    invalid('cli', '', 'Use check, resolve or evaluate');
  const flags = new Map();
  for (let i = 0; i < args.length; i += 2) {
    if (
      !['--contract', '--evidence'].includes(args[i]) ||
      !args[i + 1] ||
      flags.has(args[i])
    )
      invalid('cli', '', 'Check flag pairs');
    flags.set(args[i], args[i + 1]);
  }
  const bundle = loadContract(
    flags.get('--contract') ?? '.panda-suite/design/contract.json',
  );
  const scenarios = resolveTokens(bundle);
  if (mode === 'resolve')
    return {
      digest: manifest(bundle).digest,
      language: bundle.contract.design.language,
      adapter: bundle.contract.implementation.component_library,
      scenarios,
    };
  if (mode === 'check') return manifest(bundle);
  if (!flags.has('--evidence')) invalid('cli', '', 'Provide --evidence FILE');
  const report = evaluate(bundle, typed(flags.get('--evidence'), 'evidence'));
  process.exitCode = report.exit;
  return report;
}
try {
  console.log(JSON.stringify(main()));
} catch (e) {
  process.exitCode = 2;
  console.log(
    JSON.stringify({
      code: e.code ?? 'invalid',
      file: e.file ?? 'cli',
      pointer: e.pointer ?? '',
      remedy: e.message,
    }),
  );
}
