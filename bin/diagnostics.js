'use strict';
function failure(status, code, message) {
  return { status, data: {}, diagnostics: [{ code, severity: 'error', message }] };
}
function print(options, { status, data, diagnostics = [] }) {
  diagnostics.sort((a, b) =>
    ['code', 'path', 'task'].reduce(
      (n, k) => n || String(a[k] ?? '').localeCompare(String(b[k] ?? '')),
      0,
    ),
  );
  const report = { schema_version: 1, command: options.command, status, data, diagnostics };
  if (!options.json && (options.adlc || options.command === 'suggest'))
    console.log(require('./discovery').render(report));
  else console.log(JSON.stringify(report, null, options.json ? 0 : 2));
  process.exitCode =
    { ok: 0, legacy_sequential: 0, invalid: 1, unavailable: 2, error: 2 }[status] ?? 2;
}
module.exports = { failure, print };
