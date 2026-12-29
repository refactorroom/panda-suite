const modes =
  'discover plan design system implement shadcn mui component redesign migrate audit validate repair document'.split(
    ' ',
  );
exports.route = (text, options) => {
  const { authorized, targets, libraries } = options ?? {};
  const first = text.trim().toLowerCase().split(/\s+/)[0];
  const mode = modes.includes(first)
    ? first
    : /^build a react component\b/i.test(text)
      ? 'component'
      : 'discover';
  return {
    mode,
    write:
      ['authorized', 'targets', 'libraries'].every(key => Object.hasOwn(options ?? {}, key)) &&
      authorized === true &&
      targets === 1 &&
      (libraries === 1 || (libraries === 2 && mode === 'migrate')) &&
      !['discover', 'plan', 'audit', 'validate'].includes(mode),
  };
};
exports.restore = (before, current, pilot) => {
  for (const key of ['provider', 'import']) {
    if (![before, current, pilot].every(
      row => row && Object.hasOwn(row, key) && typeof row[key] === 'string' && row[key].trim(),
    ) || (current[key] !== pilot[key] && current[key] !== before[key]))
      return { conflict: true, proposal: current };
  }
  return {
    conflict: false,
    proposal: { ...current, provider: before.provider, import: before.import },
  };
};
