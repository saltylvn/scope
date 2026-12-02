import type { Unit, Value } from "../data/types";

const usdFull = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const usdCompact = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  notation: "compact",
  maximumFractionDigits: 1,
});
const count = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

/** A metric value as people read it. `compact` shortens money for headline cards ($260.9K). */
export function formatMetric(unit: Unit, value: number | null | undefined, compact = false): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  switch (unit) {
    case "usd":
      return compact && Math.abs(value) >= 10_000 ? usdCompact.format(value) : usdFull.format(value);
    case "percent":
      return `${(value * 100).toFixed(1).replace(/\.0$/, "")}%`;
    case "minutes":
      return formatMinutes(value);
    case "count":
      return count.format(value);
  }
}

export function formatMinutes(minutes: number): string {
  if (minutes < 60) return `${Math.round(minutes)} min`;
  const hours = minutes / 60;
  if (hours < 48) return `${hours.toFixed(1).replace(/\.0$/, "")} h`;
  return `${Math.round(hours / 24)} days`;
}

const dateFmt = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
const dateTimeFmt = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  hour: "numeric",
  minute: "2-digit",
  timeZone: "UTC",
  timeZoneName: "short",
});

export function formatDate(iso: string): string {
  return dateFmt.format(new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso));
}

export function formatDateTime(iso: string): string {
  return dateTimeFmt.format(new Date(iso));
}

/** Column names become headers: `days_since_touch` → "Days since touch". */
export function columnLabel(name: string): string {
  const words = name.replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export type ColumnKind = "usd" | "percent" | "number" | "date" | "datetime" | "boolean" | "list" | "text";

/** How to show a column, from its name and values. Marts follow these naming rules. */
export function columnKind(name: string, sample: Value | undefined): ColumnKind {
  if (Array.isArray(sample)) return "list";
  if (typeof sample === "boolean" || /^is_/.test(name)) return "boolean";
  if (/(^|_)(amount|target|revenue)$/.test(name) || name === "amount") return "usd";
  if (/(^|_)rate$/.test(name)) return "percent";
  if (/_at$/.test(name)) return "datetime";
  if (/(^|_)(date|month|week)$/.test(name)) return "date";
  if (typeof sample === "number") return "number";
  return "text";
}

export function formatCell(kind: ColumnKind, value: Value): string {
  if (value === null || value === undefined) return "—";
  switch (kind) {
    case "usd":
      return usdFull.format(Number(value));
    case "percent":
      return `${(Number(value) * 100).toFixed(1).replace(/\.0$/, "")}%`;
    case "number":
      return count.format(Number(value));
    case "date":
      return formatDate(String(value));
    case "datetime":
      return formatDateTime(String(value));
    case "boolean":
      return value ? "Yes" : "No";
    case "list":
      return (value as Value[]).join("; ");
    case "text":
      return String(value).replace(/_/g, " ");
  }
}
