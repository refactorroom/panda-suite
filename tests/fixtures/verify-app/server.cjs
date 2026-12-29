'use strict';
const fs = require('node:fs');
const http = require('node:http');
const { fork } = require('node:child_process');
const { VERIFY_STATE: file, VERIFY_TOKEN: token } = process.env;

// A cooperative service owns its worker and waits for its exit before returning.
if (process.argv[2] === 'worker') {
  process.on('disconnect', () => process.exit(0));
  process.send('started');
} else {
  const worker = fork(__filename, ['worker']);
  const server = http.createServer((req, res) => {
    res.setHeader('x-verify-token', token);
    if (req.url === '/ready') return res.end('ready');
    if (req.url === '/wait') {
      fs.writeFileSync(file + '.waiting', 'waiting');
      return;
    }
    if (req.url === '/report') {
      fs.writeFileSync(file, JSON.stringify({ reads: 1 }), { flag: 'wx' });
      return res.end('report 1');
    }
    res.writeHead(503).end();
  });
  process.once('SIGTERM', () => {
    server.close();
    server.closeAllConnections();
    worker.once('exit', (code) => {
      fs.writeFileSync(file + '.exit', JSON.stringify({ pid: worker.pid, code }));
      process.disconnect();
    });
    worker.disconnect();
  });
  worker.once('message', () => {
    server.listen(0, '127.0.0.1', () => {
      fs.writeFileSync(file + '.worker', String(worker.pid));
      process.send({ port: server.address().port, token });
    });
  });
}
