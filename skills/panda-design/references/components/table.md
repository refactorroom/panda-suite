# DataTable

Choose a native table for static cells. Add a grid only with full directional navigation tests. Use stable IDs across paging and sorting, named header buttons with aria-sort on the active header, labelled checkboxes and a caption. Keep focus on the sort button. Use the table.focus role for an unclipped focus-visible outline. Never remove native focus without a tested replacement.

Reserve scroll clearance on the selection checkbox for the full outline plus its offset. The shared fixture uses 0.5rem of scroll margin for a 2px outline with a 2px offset. At native 400% zoom, sort by keyboard and Tab into the first row. Check that the outer edge of the focus ring fits on every side of the visual viewport without manual scrolling. Measure fractional CSS pixels. Do not shrink the indicator to make it fit.

Start from the example component record. Document ownership, typed events, variant axes, slots, ref target, client boundary and performance goal. Controlled selection emits one new ID list per action and renders only the parent value. Otherwise initialize once from defaultSelected. Never copy props into an effect to synchronize both. Keep the last valid rows during retry. Test long labels, localization, missing values, busy announcements, sorting and large datasets. Profile before virtualization. Supply accessible paging.

For each state specify entry, observable output, focus, event count, exit and recovery or a reason for exclusion. Test through existing Storybook or Ladle stories, Testing Library and Vitest where present, then verify keyboard and zoom in a browser.

Use the structured states in the component schema. Each applicable state names a test ID. Record per-action event counts including zero. Link test IDs to observed results in the evidence artifact and leave uncovered checks unverified. A state with only a reason is excluded from this matrix.
