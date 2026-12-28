// This consumer requires integer minor units, including after an upgrade.
const fs = require('node:fs');
const quote = require('billing');
const amount = quote(21);
if (!Number.isSafeInteger(amount) || amount !== 42) {
  process.exitCode = 65; // Incompatible result, distinct from a load or runtime failure.
} else {
  const version = require('billing/package.json').version;
  fs.writeFileSync('build.json', JSON.stringify({ version, amount }));
}
