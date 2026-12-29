import * as React from 'react';
import { controls, nextSelection } from './table';
type Row = { id: string; label?: string | null };
type Change = (ids: string[]) => void;
type Props = {
  rows: Row[];
  disabled?: boolean;
  toolbar?: React.ReactNode;
  readOnly?: boolean;
  cell?: (row: Row) => React.ReactNode;
  density?: 'compact' | 'comfortable';
  loading?: boolean;
  filtered?: boolean;
  error?: boolean;
  onRetry?: () => void;
  onSort?: (key: string) => void;
} & (
  | { selected: string[]; defaultSelected?: never; onSelectionChange: Change }
  | { selected?: never; defaultSelected?: string[]; onSelectionChange?: Change }
);
export const DataTable = React.forwardRef<HTMLTableElement, Props>(
  (props, ref) => {
    const [local, setLocal] = React.useState(props.defaultSelected ?? []);
    const [desc, sort] = React.useState(false);
    const { selectable, retry, cell } = controls(props);
    const ids = props.selected ?? local;
    const rows = [...props.rows].sort(
      (a, b) => (desc ? -1 : 1) * (a.label ?? '').localeCompare(b.label ?? ''),
    );
    return (
      <section>
        {props.toolbar}
        <table data-density={props.density} ref={ref} aria-busy={props.loading}>
          <caption>Review queue</caption>
          <thead>
            <tr>
              {selectable && <th scope="col">Select</th>}
              <th scope="col" aria-sort={desc ? 'descending' : 'ascending'}>
                <button
                  disabled={props.disabled}
                  onClick={() => {
                    sort(!desc);
                    props.onSort?.('label');
                  }}
                  type="button"
                >
                  Name
                </button>
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                {selectable && (
                  <td>
                    <input
                      type="checkbox"
                      style={{ scrollMargin: '0.5rem' }}
                      aria-label={'Select ' + r.id}
                      checked={ids.includes(r.id)}
                      disabled={props.disabled}
                      onChange={() => {
                        const next = nextSelection(ids, r.id);
                        if (props.selected === undefined) setLocal(next);
                        props.onSelectionChange?.(next);
                      }}
                    />
                  </td>
                )}
                <td>{cell(r)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p role="status">
          {props.error
            ? 'Refresh failed'
            : props.loading
              ? 'Loading'
              : rows.length
                ? rows.length + ' records'
                : props.filtered
                  ? 'No matches'
                  : 'No records'}
        </p>
        {retry && (
          <button
            type="button"
            disabled={props.disabled || props.loading}
            onClick={props.onRetry}
          >
            Retry
          </button>
        )}
      </section>
    );
  },
);
