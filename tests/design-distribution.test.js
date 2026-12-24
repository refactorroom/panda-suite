const a = require('node:assert/strict');
require('node:test')(
  'hybrid design trigger is explicit about adjacent boundaries',
  () => {
    const entry = require('../bin/public-catalog.json')['panda-design'];
    const {
      include,
      exclude,
    } = require('./fixtures/design/distribution/triggers.json');
    a.equal(entry.mode, 'hybrid');
    const [positive, negative] = entry.trigger.split('Exclude');
    for (const word of include) a.ok(positive.includes(word));
    for (const word of exclude) a.ok(negative.includes(word));
    a.deepEqual(
      Object.keys(require('../profiles.json').profiles).filter((name) =>
        require('../profiles.json').profiles[name].members.includes(
          'panda-design',
        ),
      ),
      ['full'],
    );
  },
);
