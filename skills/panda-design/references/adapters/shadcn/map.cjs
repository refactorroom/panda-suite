// Only preview static class lists. Never regenerate a locally owned component.
const legacy = 'focus-visible:ring-blue-500';
const semantic = /^focus-visible:ring-ring(?:\/(?:100|[1-9]?\d))?$/;

// Recognize only the single-root Slot and registry Button forms we can
// attribute. Keep literals out of the structural scan and retain source offsets.
function inspect(source) {
  const literals = [];
  const tokens = [];
  for (const { 0: token, index } of source.matchAll(
    /\/\/[^\n]*|\/\*[\s\S]*?\*\/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[\w$]+|[^\s]/g,
  )) {
    if (token.startsWith('//') || token.startsWith('/*')) continue;
    if (token === '\x60') return;
    if (token.startsWith('"') || token.startsWith("'")) {
      literals.push({ value: token.slice(1, -1), start: index + 1 });
      tokens.push('!' + (literals.length - 1));
    } else tokens.push(token);
  }
  const code = tokens.join(' ');
  const imports = [...code.matchAll(/\bimport ([^;!]+?) from !(\d+)/g)].filter(
    ([, , i]) => /^(radix-ui$|@radix-ui\/|@base-ui\/)/.test(literals[i].value),
  );
  if (imports.length !== 1) return;
  const [, binding, moduleId] = imports[0];
  const pkg = literals[moduleId].value;
  if (!['radix-ui', '@radix-ui/react-slot', '@base-ui/react'].includes(pkg))
    return;
  if (
    binding !== '{ Slot }' &&
    !(pkg === '@radix-ui/react-slot' && binding === '* as Slot')
  )
    return;

  const jsx = code.replace(
    /React \. ComponentProps < !\d+ >|VariantProps < typeof buttonVariants >/g,
    '',
  );
  if (jsx.split('<').length !== 2) return;
  const root =
    /(?:= >|return) (?:\( )?< (Slot \. Root|Slot|Comp) ([^<>]+) \/ >/.exec(jsx);
  if (!root) return;
  if (root[1] === 'Comp') {
    const alias =
      /const Comp = asChild \? Slot \. Root : !(\d+) (?:; )?return /.exec(jsx);
    if (!alias || literals[alias[1]].value !== 'button') return;
  } else if (
    root[1] === 'Slot' &&
    (pkg === 'radix-ui' || binding === '* as Slot')
  )
    return;
  // A second local binding could shadow the imported primitive or CVA base.
  const uses = (name) => tokens.filter((t) => t === name).length;
  if (uses('Slot') !== 2 || (root[1] === 'Comp' && uses('Comp') !== 2)) return;
  const attrs = root[2];
  const parts = attrs.split('className =');
  if (parts.length !== 2) return;
  // Ignore assignments in expressions and namespaced or hyphenated attributes.
  const prefix = parts[0].trimEnd();
  if (/[-:.]$/.test(prefix)) return;
  let depth = 0;
  for (const token of prefix.split(' ')) {
    if (token === '{') depth++;
    if (token === '}') depth--;
    if (depth < 0) return;
  }
  if (depth !== 0) return;
  let id = /(?:^| )className = !(\d+)(?: |$)/.exec(attrs)?.[1];
  if (id === undefined) {
    if (
      !/(?:^| )className = \{ cn \( buttonVariants \( (?:\) , className|\{ variant , size , className \} \)) \) \}(?: |$)/.test(
        attrs,
      )
    )
      return;
    if (
      jsx
        .replace(/export \{ Button , buttonVariants \}/g, '')
        .split(/\bbuttonVariants\b/).length !== 3
    )
      return;
    const bases = [
      ...code.matchAll(/\bconst buttonVariants = cva \( !(\d+) [,)]/g),
    ];
    if (bases.length !== 1) return;
    id = bases[0][1];
  }
  const { value, start } = literals[id];
  let candidate;
  for (const match of value.matchAll(/\S+/g)) {
    const utility = match[0];
    if (utility === legacy || semantic.test(utility)) {
      if (candidate) return;
      candidate = { utility, start: start + match.index };
    } else if (
      /^focus-visible:ring-/.test(utility) &&
      !/^focus-visible:ring-(?:\d+|\[\d+(?:\.\d+)?px\]|offset-.+|inset)$/.test(
        utility,
      )
    )
      return;
  }
  if (candidate)
    return {
      primitive: pkg === '@base-ui/react' ? 'base' : 'radix',
      ...candidate,
    };
}

exports.patch = ({ config, source }, focus) => {
  const target = typeof source === 'string' && inspect(source);
  if (
    !config?.aliases?.ui ||
    !config.tailwind?.cssVariables ||
    !config.tailwind.css ||
    !target ||
    typeof focus !== 'string' ||
    !focus.trim()
  ) {
    return {
      unsupported: 'Inspect aliases, primitive and local focus mapping',
    };
  }
  const { primitive, utility, start } = target;
  return {
    primitive,
    source:
      utility === legacy
        ? source.slice(0, start) +
          'focus-visible:ring-ring' +
          source.slice(start + legacy.length)
        : source,
    focus,
    variables: /var\(\s*--ring\s*[,)]/.test(focus) ? {} : { '--ring': focus },
  };
};
