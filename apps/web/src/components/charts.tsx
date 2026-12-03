import { type ReactNode, useState } from "react";

import type { Row } from "../data/types";
import { DataTable } from "./DataTable";

/**
 * Scope's own small SVG charts (no charting library). Rules from the brand guide §6 and the
 * data-viz method: one hue per chart (series told apart by lightness, a legend, and direct
 * labels), thin bars with 4px rounded data-ends, hairline axes, a hover tooltip, and a table view.
 */

export function ChartFrame({
  title,
  subtitle,
  table,
  legend,
  children,
}: {
  title: string;
  subtitle?: string;
  table: Row[];
  legend?: ReactNode;
  children: ReactNode;
}) {
  const [asTable, setAsTable] = useState(false);
  return (
    <figure className="flex flex-col gap-3">
      <figcaption className="flex items-start justify-between gap-3">
        <div>
          <div className="font-semibold">{title}</div>
          {subtitle && <div className="text-sm text-ink-2">{subtitle}</div>}
        </div>
        <button
          type="button"
          onClick={() => setAsTable(!asTable)}
          className="shrink-0 rounded-md border border-line px-2 py-1 text-xs text-ink-2 hover:border-line-strong hover:text-ink"
        >
          {asTable ? "Show chart" : "Show table"}
        </button>
      </figcaption>
      {asTable ? <DataTable rows={table} label={`${title} table`} /> : children}
      {!asTable && legend}
    </figure>
  );
}

export function Legend({ items }: { items: { label: string; swatch: string }[] }) {
  return (
    <ul className="flex flex-wrap gap-4 text-xs text-ink-2">
      {items.map((i) => (
        <li key={i.label} className="flex items-center gap-1.5">
          <span aria-hidden="true" className={`inline-block h-2.5 w-2.5 rounded-sm ${i.swatch}`} />
          {i.label}
        </li>
      ))}
    </ul>
  );
}

/** A path for a bar with 4px rounded corners on the data end only. */
function barPath(x: number, y: number, w: number, h: number, end: "top" | "right"): string {
  const r = Math.min(4, w / 2, h / 2);
  if (w <= 0 || h <= 0) return "";
  if (end === "top") {
    return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
  }
  return `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x}Z`;
}

function Tooltip({ text, left, top }: { text: string; left: string; top: number }) {
  return (
    <div
      role="status"
      className="pointer-events-none absolute z-10 -translate-x-1/2 -translate-y-full rounded-md border border-line-strong bg-surface px-2 py-1 text-xs whitespace-nowrap text-ink"
      style={{ left, top: top - 6 }}
    >
      {text}
    </div>
  );
}

/** Vertical columns for one series over time. */
export function ColumnChart({
  points,
  format,
  height = 180,
}: {
  points: { label: string; value: number }[];
  format: (v: number) => string;
  height?: number;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const width = 640;
  const pad = { top: 12, bottom: 22, left: 4, right: 4 };
  const max = Math.max(1, ...points.map((p) => p.value));
  const slot = (width - pad.left - pad.right) / Math.max(1, points.length);
  const barW = Math.min(24, slot - 2);
  const plotH = height - pad.top - pad.bottom;
  const best = points.reduce((b, p, i) => (p.value > (points[b]?.value ?? -1) ? i : b), 0);

  return (
    <div className="relative">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full" role="img" aria-label="Column chart">
        <line x1={0} x2={width} y1={height - pad.bottom} y2={height - pad.bottom} stroke="var(--line)" />
        {points.map((p, i) => {
          const h = (p.value / max) * plotH;
          const x = pad.left + i * slot + (slot - barW) / 2;
          const y = height - pad.bottom - h;
          return (
            <g key={p.label}>
              <path d={barPath(x, y, barW, h, "top")} fill="var(--c-info)" opacity={hover === null || hover === i ? 1 : 0.5} />
              {i === best && p.value > 0 && (
                <text x={x + barW / 2} y={y - 4} textAnchor="middle" fontSize={11} fill="var(--ink-2)">
                  {format(p.value)}
                </text>
              )}
              {(i % 3 === 0 || i === points.length - 1) && (
                <text x={x + barW / 2} y={height - 6} textAnchor="middle" fontSize={10} fill="var(--ink-3)">
                  {p.label}
                </text>
              )}
              <rect
                x={pad.left + i * slot}
                y={pad.top}
                width={slot}
                height={plotH}
                fill="transparent"
                onMouseEnter={() => setHover(i)}
                onMouseLeave={() => setHover(null)}
              />
            </g>
          );
        })}
      </svg>
      {hover !== null && points[hover] && (
        <Tooltip
          text={`${points[hover]!.label}: ${format(points[hover]!.value)}`}
          left={`${((pad.left + hover * slot + slot / 2) / width) * 100}%`}
          top={pad.top}
        />
      )}
    </div>
  );
}

/** Horizontal bars, one row per category, with a lighter "total" bar behind a solid "part". */
export function PairedBars({
  rows,
  format,
}: {
  rows: { label: string; total: number; part: number }[];
  format: (v: number) => string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const max = Math.max(1, ...rows.map((r) => r.total));
  const rowH = 30;
  const labelW = 150;
  const width = 640;
  const plotW = width - labelW - 80;
  const height = rows.length * rowH + 4;
  return (
    <div className="relative">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full" role="img" aria-label="Bar chart">
        <line x1={labelW} x2={labelW} y1={0} y2={height} stroke="var(--line)" />
        {rows.map((r, i) => {
          const y = i * rowH + 7;
          return (
            <g key={r.label} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
              <text x={labelW - 8} y={y + 12} textAnchor="end" fontSize={12} fill="var(--ink-2)">
                {r.label}
              </text>
              <path d={barPath(labelW, y, (r.total / max) * plotW, 16, "right")} fill="var(--c-info)" opacity={0.3} />
              <path d={barPath(labelW, y, (r.part / max) * plotW, 16, "right")} fill="var(--c-info)" />
              <text x={labelW + (r.total / max) * plotW + 6} y={y + 12} fontSize={11} fill="var(--ink-2)">
                {format(r.total)}
              </text>
              <rect x={0} y={i * rowH} width={width} height={rowH} fill="transparent" />
            </g>
          );
        })}
      </svg>
      {hover !== null && rows[hover] && (
        <div role="status" className="absolute right-0 top-0 rounded-md border border-line-strong bg-surface px-2 py-1 text-xs">
          {rows[hover]!.label}: {format(rows[hover]!.part)} of {format(rows[hover]!.total)}
        </div>
      )}
    </div>
  );
}

/**
 * Pace against goal: won so far, plus the weighted forecast, against the goal line.
 * Green when on pace, red when behind (brand guide §6). Won is solid; the forecast, which is
 * not yet certain, is hatched in the same hue.
 */
export function PaceBar({
  won,
  forecast,
  goal,
  format,
}: {
  won: number;
  forecast: number;
  goal: number;
  format: (v: number) => string;
}) {
  const onPace = won + forecast >= goal;
  const color = onPace ? "var(--c-good)" : "var(--c-bad)";
  const max = Math.max(goal, won + forecast) * 1.08;
  const w = 640;
  const x = (v: number) => (v / max) * w;
  return (
    <svg viewBox={`0 0 ${w} 48`} className="w-full" role="img" aria-label={`Won ${format(won)}, forecast ${format(forecast)}, goal ${format(goal)}`}>
      <defs>
        <pattern id="pace-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="6" height="6" fill={color} opacity={0.18} />
          <line x1="0" y1="0" x2="0" y2="6" stroke={color} strokeWidth="2" />
        </pattern>
      </defs>
      <rect x={0} y={14} width={w} height={20} rx={4} fill="var(--surface-2)" />
      <path d={barPath(0, 14, x(won), 20, "right")} fill={color} />
      {forecast > 0 && <path d={barPath(x(won) + 2, 14, Math.max(0, x(forecast) - 2), 20, "right")} fill="url(#pace-hatch)" />}
      <line x1={x(goal)} x2={x(goal)} y1={6} y2={42} stroke="var(--ink-3)" strokeWidth={2} strokeDasharray="4 3" />
    </svg>
  );
}
