const a = require('node:assert/strict'),
  {
    patch,
  } = require('../skills/panda-design/references/adapters/shadcn/map.cjs');
require('node:test')('source owns primitive and customization', () => {
  for (const p of require('./fixtures/design/shadcn/projects.json')) {
    const before = structuredClone(p),
      out = patch(p, 'var(--ring)');
    a.deepEqual(p, before);
    if (!p.config) {
      a.ok(out.unsupported);
      continue;
    }
    a.equal(out.primitive, p.expected);
    a.equal(
      out.source.replace(
        'focus-visible:ring-ring',
        'focus-visible:ring-blue-500',
      ),
      p.source,
    );
    a.equal(out.focus, 'var(--ring)');
  }
});
require('node:test')(
  'preserve existing variable binding without self references',
  () => {
    const source = require('./fixtures/design/shadcn/projects.json')[0];
    a.deepEqual(patch(source, 'var(--ring)').variables, {});
  },
);

const test = require('node:test');
const { config } = require('./fixtures/design/shadcn/projects.json')[0];
const button = (classes, primitive = 'radix-ui') => `
import { Slot } from "${primitive}"
const buttonVariants = cva(
  "brand-control focus-visible:ring-[3px] ${classes} disabled:opacity-50",
  { variants: { variant: { destructive: "focus-visible:ring-destructive/20 dark:focus-visible:ring-destructive/40" } } }
)
const Button = ({ className, ...props }) => <Slot.Root {...props} className={cn(buttonVariants(), className)} />
`;

test('registry umbrella import and semantic opacity preserve the entire local source', () => {
  for (const classes of [
    'focus-visible:ring-ring/50',
    'focus-visible:ring-ring',
    'focus-visible:ring-ring/75',
  ]) {
    const source = button(classes);
    const out = patch({ config, source }, '#123456');
    a.equal(out.primitive, 'radix');
    a.equal(out.source, source);
    a.deepEqual(out.variables, { '--ring': '#123456' });
    a.deepEqual(patch({ config, source }, 'var(--ring)').variables, {});
  }
});

test('only change one legacy base utility and allow repeat application', () => {
  const old = 'focus-visible:ring-blue-500';
  const source = button(old).replace('focus-visible:ring-destructive/20', old);
  const out = patch({ config, source }, '#123456');
  a.equal(out.source, source.replace(old, 'focus-visible:ring-ring'));
  a.deepEqual(patch({ config, source: out.source }, '#123456'), out);
});

test('ambiguous or unrelated sources do not yield edits', () => {
  const old = 'focus-visible:ring-blue-500';
  for (const source of [
    button(old + ' ' + old),
    button(old + ' focus-visible:ring-ring/50'),
    button(old + '0'),
    button(old + '/40'),
    button('dark:' + old),
    button('focus-visible:ring-brand') + '// ' + old,
    button('focus-visible:ring-brand') +
      '\nconst documentation = "' +
      old +
      '"',
    button(old, 'radix-ui-extra'),
    button(old) + '\nimport { Button } from "@base-ui/react"',
    button(old).replace('import { Slot }', '// import { Slot }'),
    button(old).replace('import { Slot }', 'import type { Slot }'),
    button(old).replace('import { Slot }', 'import { Dialog }'),
  ])
    a.ok(patch({ config, source }, '#123456').unsupported, source);
});
test('non-utility assignments and dynamic bases stay untouched', () => {
  const old = 'focus-visible:ring-blue-500';
  for (const source of [
    button('focus-visible:ring-brand') + '\nconst className = "' + old + '"',
    button(old).replace(
      'disabled:opacity-50",',
      'disabled:opacity-50" + extra,',
    ),
    button(old + ' focus-visible:ring-brand'),
    button(old).replace('import { Slot }', 'import { type Slot }'),
  ])
    a.ok(patch({ config, source }, '#123456').unsupported, source);
});

test('only an attributable runtime root can own the utility', () => {
  const old = 'focus-visible:ring-blue-500';
  const scoped = 'import { Slot } from "@radix-ui/react-slot"';
  const child = '<span className="' + old + '">Help</span>';
  for (const source of [
    scoped.replace('{ Slot }', '{ type Slot }') +
      '; const Button = () => <Slot className="' +
      old +
      '" />',
    scoped + '; const Button = () => <button className="' + old + '" />',
    scoped +
      '; const Button = () => <Slot className={styles()}>' +
      child +
      '</Slot>',
    scoped +
      '; const Button = () => <div><Slot className="' +
      old +
      '" /></div>',
    button(old).replace('buttonVariants()', 'other()'),
    button(old).replace('Slot.Root', 'Other'),
  ])
    a.ok(patch({ config, source }, '#123456').unsupported, source);
});

test('className must be the actual root attribute', () => {
  const p = require('./fixtures/design/shadcn/projects.json')[0];
  for (const name of ['data-className', 'onClick={() => { className']) {
    const source = p.source
      .replace('className=', name + '=')
      .replace('"/>', name.startsWith('onClick') ? '" } } />' : '"/>');
    a.ok(patch({ ...p, source }, '#123456').unsupported);
  }
});
