const modes =
  'discover plan design system implement shadcn mui component redesign migrate audit validate repair document'.split(
    ' ',
  );
exports.route = (
  text,
  { authorized = false, targets = 1, libraries = 1 } = {},
) => {
  const first = text.trim().toLowerCase().split(/\s+/)[0];
  const mode = modes.includes(first)
    ? first
    : /^build a react component\b/i.test(text)
      ? 'component'
      : 'discover';
  return {
    mode,
    write:
      authorized === true &&
      targets === 1 &&
      (libraries === 1 || (libraries === 2 && mode === 'migrate')) &&
      !['discover', 'plan', 'audit', 'validate'].includes(mode),
  };
};
exports.restore = (before, current) => ({
  ...current,
  provider: before.provider,
  import: before.import,
});
