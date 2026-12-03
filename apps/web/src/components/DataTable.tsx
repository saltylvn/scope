import { type ReactNode, useMemo, useState } from "react";

import type { Row, Value } from "../data/types";
import { type ColumnKind, columnKind, columnLabel, formatCell } from "../lib/format";

export interface Column {
  key: string;
  label?: string;
  kind?: ColumnKind;
  render?: (row: Row) => ReactNode;
}

const PAGE = 20;
const NUMERIC: ColumnKind[] = ["usd", "percent", "number"];

function compare(a: Value, b: Value): number {
  if (a === b) return 0;
  if (a === null) return 1;
  if (b === null) return -1;
  if (typeof a === "number" && typeof b === "number") return a - b;
  return String(a).localeCompare(String(b));
}

/**
 * The console table pattern: sort by any header, filter by text, "1–20 of N" paging.
 * Columns default to every column in the rows except internal ids, labelled and formatted
 * from their names.
 */
export function DataTable({
  rows,
  columns,
  label,
  empty = "No records.",
}: {
  rows: Row[];
  columns?: Column[];
  label: string;
  empty?: string;
}) {
  const cols = useMemo<Column[]>(() => {
    const base = columns ?? Object.keys(rows[0] ?? {})
        .filter((key) => key !== "id" && !key.endsWith("_id"))
        .map((key): Column => ({ key }));
    return base.map((c) => ({
      ...c,
      label: c.label ?? columnLabel(c.key),
      kind: c.kind ?? columnKind(c.key, rows.find((r) => r[c.key] !== null)?.[c.key]),
    }));
  }, [columns, rows]);
  const [sort, setSort] = useState<{ key: string; dir: 1 | -1 } | null>(null);
  const [filter, setFilter] = useState("");
  const [page, setPage] = useState(0);

  const shown = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    let out = needle
      ? rows.filter((r) => cols.some((c) => formatCell(c.kind!, r[c.key] ?? null).toLowerCase().includes(needle)))
      : rows;
    if (sort) out = [...out].sort((a, b) => sort.dir * compare(a[sort.key] ?? null, b[sort.key] ?? null));
    return out;
  }, [rows, cols, filter, sort]);

  const pages = Math.max(1, Math.ceil(shown.length / PAGE));
  const current = Math.min(page, pages - 1);
  const slice = shown.slice(current * PAGE, current * PAGE + PAGE);
  const from = shown.length ? current * PAGE + 1 : 0;
  const to = current * PAGE + slice.length;

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <input
          type="search"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value);
            setPage(0);
          }}
          placeholder="Find records"
          aria-label={`Filter ${label}`}
          className="w-full rounded-lg sm:w-64 border border-line-strong bg-canvas px-3 py-1.5 text-sm placeholder:text-ink-3"
        />
        <div className="flex items-center gap-2 text-sm text-ink-2">
          <span className="num" data-testid="range">
            {from}–{to} of {shown.length}
          </span>
          <button
            type="button"
            className="rounded-full border border-line px-2.5 py-0.5 disabled:opacity-40"
            onClick={() => setPage(current - 1)}
            disabled={current === 0}
            aria-label="Previous page"
          >
            ‹
          </button>
          <button
            type="button"
            className="rounded-full border border-line px-2.5 py-0.5 disabled:opacity-40"
            onClick={() => setPage(current + 1)}
            disabled={current >= pages - 1}
            aria-label="Next page"
          >
            ›
          </button>
        </div>
      </div>
      <div className="overflow-x-auto rounded-lg border border-line">
        <table className="w-full border-collapse text-sm" aria-label={label}>
          <thead className="bg-surface-2 text-left text-ink-2">
            <tr>
              {cols.map((c) => {
                const active = sort?.key === c.key;
                return (
                  <th
                    key={c.key}
                    scope="col"
                    aria-sort={active ? (sort!.dir === 1 ? "ascending" : "descending") : "none"}
                    className={`px-3 py-2 font-semibold whitespace-nowrap ${NUMERIC.includes(c.kind!) ? "text-right" : ""}`}
                  >
                    <button
                      type="button"
                      className="inline-flex items-center gap-1 hover:text-ink"
                      onClick={() => setSort(active && sort!.dir === 1 ? { key: c.key, dir: -1 } : { key: c.key, dir: 1 })}
                    >
                      {c.label}
                      <span aria-hidden="true" className="text-ink-3">
                        {active ? (sort!.dir === 1 ? "▲" : "▼") : "↕"}
                      </span>
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {slice.length === 0 && (
              <tr>
                <td colSpan={cols.length} className="px-3 py-6 text-center text-ink-3">
                  {empty}
                </td>
              </tr>
            )}
            {slice.map((row, i) => (
              <tr key={String(row.id ?? i)} className="border-t border-line">
                {cols.map((c) => (
                  <td
                    key={c.key}
                    className={`px-3 py-2 align-top ${NUMERIC.includes(c.kind!) ? "num text-right" : ""}`}
                  >
                    {c.render ? c.render(row) : formatCell(c.kind!, row[c.key] ?? null)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
