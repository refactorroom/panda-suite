import type { ReactNode } from 'react';
type Row = { id: string; label?: string | null };
type Cell = (row: Row) => ReactNode;
export function controls(props: {
  readOnly?: boolean;
  error?: boolean;
  onRetry?: () => void;
  cell?: Cell;
}): { selectable: boolean; retry: boolean; cell: Cell };
export function nextSelection(ids: string[], id: string): string[];
