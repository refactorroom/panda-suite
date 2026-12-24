exports.controls = (props) => ({
  selectable: !props.readOnly,
  retry: Boolean(props.error && typeof props.onRetry === 'function'),
  cell: props.cell ?? ((row) => row.label ?? 'Unavailable'),
});
exports.nextSelection = (ids, id) =>
  ids.includes(id) ? ids.filter((value) => value !== id) : [...ids, id];
// Pure behavioral model. Rendering and focus visibility require a browser.
exports.table = (props) => {
  let local = props.defaultSelected ?? [];
  return {
    rows: props.rows,
    selection: () => props.selected ?? local,
    select(id) {
      if (props.disabled || !exports.controls(props).selectable) return;
      const ids = exports.nextSelection(this.selection(), id);
      if (props.selected === undefined) local = [...ids];
      props.onSelectionChange?.([...ids]);
    },
    sort() {
      this.rows = [...this.rows].sort((a, b) =>
        (b.label ?? '').localeCompare(a.label ?? ''),
      );
      this.focus = 'sort';
    },
    refresh(rows, filtered = false) {
      if (!rows) return 'retry';
      this.rows = rows;
      return rows.length ? 'ready' : filtered ? 'no matches' : 'no records';
    },
  };
};
