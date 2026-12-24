// Run after the G2 native Chrome zoom replay. The replay checks the control
// box; this gate additionally checks the outline, including its offset.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const report = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
assert.deepEqual(report.errors, []);
assert.equal(report.cases.length, 48);
const clipped = [];
for (const kit of ['shadcn', 'mui']) {
  for (const factor of [1, 2, 4]) {
    const rows = report.cases.filter((r) => r.kit === kit && r.factor === factor);
    assert.equal(rows.length, 8);
    const combinations = new Set();
    for (const row of rows) {
      assert.ok(['swiss', 'material-3'].includes(row.language));
      assert.ok(['light', 'dark'].includes(row.scheme));
      assert.equal(typeof row.reduced, 'boolean');
      combinations.add([row.language, row.scheme, row.reduced].join('/'));
      assert.equal(row.passed, true, row.error);
      assert.equal(row.geometry.dpr, factor);
      const box = row.focus.find((f) => f.settled.name === 'Select a')?.settled;
      assert.ok(box?.active && box.visible && parseFloat(box.outline) >= 2);
      assert.ok(box.ringExtent - parseFloat(box.outline) >= 2, 'Preserve the outline offset');
      const clearance = Math.min(box.left, box.top, row.geometry.inner - box.right,
        box.height - box.bottom);
      if (!(clearance >= box.ringExtent)) {
        clipped.push({ kit, factor, language: row.language, scheme: row.scheme,
          reduced: row.reduced, clearance, required: box.ringExtent });
      }
    }
    assert.equal(combinations.size, 8);
  }
}
assert.deepEqual(clipped, [], 'Checkbox focus outline clipped in ' + clipped.length + ' cases');
console.log('All 48 keyboard-focused checkbox outlines fit the visual viewport.');
