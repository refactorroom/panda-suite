// Run locally with the dev-only modules in NODE_PATH. No test server or external assets.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const { chromium } = require('playwright-core');

const out = process.argv[2];
fs.mkdirSync(out, { recursive: true });
const read = (file) => fs.readFileSync(path.join(__dirname, file), 'utf8');
const digest = (bytes) => createHash('sha256').update(bytes).digest('hex');
const css = read('form.css');
const plain = read('plain.html');
const react = require('esbuild').buildSync({
  entryPoints: [path.join(__dirname, 'contact.jsx')],
  bundle: true, write: false, nodePaths: [process.env.NODE_PATH],
  define: { 'process.env.NODE_ENV': '"production"' },
}).outputFiles[0].text;
const copies = {
  de: {
    name: 'Vollständiger Name der für die Rechnungszustellung verantwortlichen Kontaktperson',
    submit: 'Kontaktinformationen verbindlich bestätigen und übermitteln',
    error: 'Bitte geben Sie Ihren vollständigen Namen ein.',
    rejected: 'Speichern fehlgeschlagen. Bitte erneut versuchen.',
    loading: 'Wird gespeichert', success: 'Gespeichert',
  },
  ar: {
    name: 'الاسم الكامل لجهة الاتصال المسؤولة عن استلام الفواتير',
    submit: 'تأكيد معلومات الاتصال وإرسالها',
    error: 'يرجى إدخال اسمك الكامل.',
    rejected: 'تعذّر الحفظ. حاول مرة أخرى.',
    loading: 'جار الحفظ', success: 'تم الحفظ',
  },
};
const faults = { focus: ':focus-visible { outline: none }', overflow: 'label { min-width: 150vw }' };

function measure(direction) {
  // Fixture surfaces are opaque solid colors. Transparent text containers use body white.
  const luminance = (color) => {
    const [r, g, b] = color.match(/\d+/g).map((n) => n / 255)
      .map((c) => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4);
    return .2126 * r + .7152 * g + .0722 * b;
  };
  const paper = getComputedStyle(document.body).backgroundColor;
  const contrast = (a, b) => {
    const x = luminance(a), y = luminance(b);
    return (Math.max(x, y) + .05) / (Math.min(x, y) + .05);
  };
  const active = document.activeElement;
  const focus = getComputedStyle(active);
  const elements = [...document.querySelectorAll('form, label, input, button, [role]')];
  const fits = elements.every((node) => {
    const rect = node.getBoundingClientRect();
    return rect.left >= 0 && rect.right <= innerWidth && node.scrollWidth <= node.clientWidth;
  });
  const ratios = elements.map((node) => {
    const style = getComputedStyle(node);
    return contrast(style.color, node.matches('button,input') ? style.backgroundColor : paper);
  });
  return {
    overflow: !fits || document.documentElement.scrollWidth > innerWidth,
    direction: getComputedStyle(document.querySelector('form')).direction === direction,
    focus: active.matches(':focus-visible') && focus.outlineStyle === 'solid'
      && parseFloat(focus.outlineWidth) >= 2 && contrast(focus.outlineColor, paper) >= 3,
    minContrast: Math.min(...ratios),
    active: active.tagName,
    sends: window.sends,
  };
}

// Check the painted ring on all four sides, including clipping by ancestors.
async function ringVisible(base64) {
  const image = new Image();
  image.src = 'data:image/png;base64,' + base64;
  await image.decode();
  const canvas = document.createElement('canvas');
  canvas.width = image.width;
  canvas.height = image.height;
  const ctx = canvas.getContext('2d');
  ctx.drawImage(image, 0, 0);
  const active = document.activeElement;
  const style = getComputedStyle(active);
  const gap = parseFloat(style.outlineOffset) + parseFloat(style.outlineWidth) / 2;
  const box = active.getBoundingClientRect();
  const x = box.x + box.width / 2, y = box.y + box.height / 2;
  return [[box.left - gap, y], [box.right + gap, y], [x, box.top - gap], [x, box.bottom + gap]]
    .every(([px, py]) => {
      const [r, g, b, a] = ctx.getImageData(px + scrollX, py + scrollY, 1, 1).data;
      return a === 255 && 'rgb(' + [r, g, b].join(', ') + ')' === style.outlineColor;
    });
}

async function inspect(page, id, surface, locale, fault) {
  const copy = copies[locale], dir = locale === 'ar' ? 'rtl' : 'ltr';
  const failures = new Set(), states = {};
  const recovery = fault === 'recovery';
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.setDefaultTimeout(5000);
  await page.route('**/*', (route) => route.abort());
  await page.setContent('<!doctype html><html lang="' + locale + '" dir="' + dir + '"><main></main></html>');
  await page.addStyleTag({ content: css + (faults[fault] || '') });
  await page.evaluate((words) => {
    window.copy = words;
    window.sends = 0;
    window.send = () => new Promise((resolve, reject) => {
      window.rejectSend = () => reject(new Error("local rejection"));
      window.sends++;
      window.finish = resolve;
    });
  }, copy);
  if (surface === 'react') await page.addScriptTag({ content: react });
  else await page.evaluate((html) => document.querySelector('main').append(
    document.createRange().createContextualFragment(html)), plain);

  const input = page.getByRole('textbox', { name: copy.name, exact: true });
  const button = page.getByRole('button', { name: copy.submit, exact: true });
  await input.waitFor();
  await button.waitFor();
  const session = await page.context().newCDPSession(page);
  async function record(state, expectedFocus) {
    const metrics = await page.evaluate(measure, dir);
    if (metrics.overflow) failures.add('overflow');
    if (expectedFocus) assert.equal(metrics.active, expectedFocus);
    assert.ok(metrics.direction && metrics.minContrast >= 4.5, JSON.stringify(metrics));
    const { nodes } = await session.send('Accessibility.getFullAXTree');
    const ax = nodes.filter((node) => !node.ignored).map((node) => ({
      role: node.role.value, name: node.name?.value, description: node.description?.value,
      props: Object.fromEntries((node.properties || []).map((p) => [p.name, p.value.value])),
    }));
    const png = await page.screenshot({ fullPage: true });
    if (expectedFocus) {
      metrics.ring = await page.evaluate(ringVisible, png.toString('base64'));
      if (!metrics.focus || !metrics.ring) failures.add('focus');
    }
    const data = JSON.stringify({ metrics, ax });
    fs.writeFileSync(path.join(out, id + '-' + state + '.png'), png);
    fs.writeFileSync(path.join(out, id + '-' + state + '.json'), data);
    states[state] = { rendered: digest(png), accessibility: digest(data) };
    return { metrics, ax };
  }
  assert.equal(await page.evaluate(() => document.activeElement.tagName), 'BODY');
  assert.equal(await input.inputValue(), '');
  await button.hover();
  assert.equal((await record('hover')).metrics.sends, 0);
  await page.mouse.move(0, 0);
  await page.keyboard.press('Tab');
  await record('focus', 'INPUT');
  await page.keyboard.press('Tab');
  await record('button', 'BUTTON');
  await page.keyboard.press('Enter');
  await page.getByRole('alert').filter({ hasText: copy.error }).waitFor();
  const error = await record('error', 'INPUT');
  assert.equal(error.metrics.sends, 0);
  assert.ok(error.ax.some((n) => n.role === 'alert' && n.props.live === 'assertive'));
  assert.ok(error.ax.some((n) => n.role === 'textbox' && n.description === copy.error
    && n.props.invalid === 'true' && n.props.focused));
  if (recovery) {
    await page.keyboard.press('Tab');
    assert.equal(await page.evaluate(() => document.activeElement.tagName), 'BUTTON');
    await page.keyboard.press('Enter');
    const again = await record('again', 'INPUT');
    assert.equal(again.metrics.sends, 0);
    assert.ok(again.ax.some(n => n.role === 'alert' && n.props.live === 'assertive'));
    assert.ok(again.ax.some(n => n.role === 'textbox' && n.description === copy.error
      && n.props.invalid === 'true' && n.props.focused));
  }
  await page.keyboard.type('Ada');
  await page.keyboard.press('Enter');
  await page.getByRole('status').filter({ hasText: copy.loading }).waitFor();
  assert.ok(await input.isDisabled() && await button.isDisabled());
  assert.equal(await page.locator('form').getAttribute('aria-busy'), 'true');
  // Chrome can expose the disabled input as focused until the next rendering update.
  await page.waitForFunction(() => document.activeElement === document.body);
  assert.equal((await record('submit')).metrics.sends, 1);
  await page.keyboard.press('Enter');
  const busy = await record('loading');
  assert.equal(busy.metrics.sends, 1);
  for (const role of ['textbox', 'button']) {
    assert.ok(busy.ax.some((n) => n.role === role && n.props.disabled && !n.props.focused));
  }
  if (recovery) {
    await page.evaluate(() => window.rejectSend());
    await page.getByRole('alert').filter({ hasText: copy.rejected }).waitFor();
    assert.equal(await page.locator('form').getAttribute('aria-busy'), 'false');
    assert.ok(await input.isEnabled() && await button.isEnabled());
    assert.equal(await input.inputValue(), 'Ada');
    const rejected = await record('rejected', 'INPUT');
    assert.equal(rejected.metrics.sends, 1);
    assert.ok(rejected.ax.some(n => n.role === 'alert' && n.props.live === 'assertive'));
    assert.ok(rejected.ax.some(n => n.role === 'textbox' && n.description === copy.rejected
      && n.props.invalid !== 'true' && n.props.focused));
    await page.keyboard.press('Enter');
    await page.getByRole('status').filter({ hasText: copy.loading }).waitFor();
    assert.ok(await input.isDisabled() && await button.isDisabled());
    assert.equal(await page.locator('form').getAttribute('aria-busy'), 'true');
    await page.keyboard.press('Enter');
    assert.equal((await record('retry')).metrics.sends, 2);
  }
  await page.evaluate(() => window.finish());
  await page.getByRole('status').filter({ hasText: copy.success }).waitFor();
  assert.ok(await input.isEnabled() && await button.isEnabled());
  assert.equal(await page.locator('form').getAttribute('aria-busy'), 'false');
  assert.equal((await record('success', 'INPUT')).metrics.sends, recovery ? 2 : 1);
  assert.equal(await page.getByRole('alert').textContent(), '');
  assert.deepEqual(errors, []);
  return { states, failures: [...failures] };
}

async function run() {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const cases = {}, recovery = {};
    for (const surface of ['react', 'plain']) {
      for (const width of [360, 1280]) {
        for (const locale of Object.keys(copies)) {
          const id = [surface, width, locale].join('-');
          // Restore the same inputs and unmodified styles in fresh contexts after each fault.
          const runs = width === 360 && locale === 'de'
            ? ['focus', 'repaired', 'overflow', 'clean'] : ['clean'];
          const retry = await browser.newPage({ viewport: { width, height: 800 }, locale });
          recovery[id] = await inspect(retry, id + '-recovery', surface, locale, 'recovery');
          await retry.close();
          for (const run of runs) {
            const page = await browser.newPage({ viewport: { width, height: 800 }, locale });
            const key = run === 'clean' ? id : id + '-' + run;
            cases[key] = await inspect(page, key, surface, locale, run);
            await page.close();
          }
        }
      }
    }
    console.log(JSON.stringify({ browser: browser.version(), cases, recovery,
      artifact: digest(JSON.stringify([react, plain, css, copies])) }));
  } finally {
    await browser.close();
  }
}
run().catch((error) => { console.error(error); process.exitCode = 1; });
