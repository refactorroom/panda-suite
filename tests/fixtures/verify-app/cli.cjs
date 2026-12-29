'use strict';
const fs = require('node:fs');
if (process.argv[2] === 'version') console.log('ledger 1');
else if (process.argv[2] === 'add') {
  fs.writeFileSync(process.env.VERIFY_STATE, JSON.stringify({ entries: 1 }), { flag: 'wx' });
  console.log('added 1');
} else process.exitCode = 1;
