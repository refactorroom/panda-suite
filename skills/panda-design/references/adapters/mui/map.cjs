// Pure preview for a slot whose local type accepts root styles.
const plain = (value) =>
  value &&
  typeof value === 'object' &&
  [Object.prototype, null].includes(Object.getPrototypeOf(value));
exports.mapTheme = (context, focus) => {
  const { version, providers, root, slots } = context;
  if (
    !version ||
    !providers?.length ||
    !slots ||
    !focus ||
    !plain(root) ||
    (Object.hasOwn(root, '&:focus-visible') && !plain(root['&:focus-visible']))
  )
    return { unsupported: 'Inspect slot declarations and effective provider' };
  return {
    ...context,
    target: providers.at(-1),
    root: {
      ...root,
      '&:focus-visible': {
        ...root['&:focus-visible'],
        outline: '2px solid ' + focus,
      },
    },
  };
};
