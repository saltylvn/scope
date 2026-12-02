/** Shapes shared by every data source. They mirror what `make demo-data` writes. */

export type Unit = "usd" | "percent" | "count" | "minutes";

export interface Company {
  org_id: string;
  company_name: string;
  source_system: string;
}

export interface MetricDef {
  id: string;
  label: string;
  description: string;
  unit: Unit;
  grain: string;
  /** Returns one row with a `value` column. References to other metrics are already expanded. */
  sql: string;
  /** Returns the rows behind the number, or null when the metric has none. */
  records: string | null;
}

export interface Snapshot {
  as_of: string;
  marts: string[];
  metrics: Record<string, number | null>;
}

/** A cell after Arrow values are made plain: timestamps and dates become ISO strings. */
export type Value = string | number | boolean | null | Value[];
export type Row = Record<string, Value>;

/** One pipeline step's latest or past run (operational table, build plan 3.8). */
export interface Run {
  component: string;
  status: "running" | "succeeded" | "failed";
  started_at: string;
  finished_at: string | null;
  detail: Record<string, Value>;
}

export interface Health {
  latest: Run[];
  runs: Run[];
  note?: string;
}

/** Thrown when the signed-in person's role does not allow a request (HTTP 403). */
export class AccessDenied extends Error {}

/**
 * Where the app's data comes from. The demo reads static files; the client deployment (task 3.8)
 * asks the API for short-lived links to the same files. Screens only ever see this interface.
 */
export interface DataSource {
  readonly kind: "demo" | "client";
  companies(): Promise<Company[]>;
  metrics(): Promise<MetricDef[]>;
  /** Every metric's value, computed when the marts were built. Paints before the database loads. */
  snapshot(org: string): Promise<Snapshot>;
  /** Run read-only SQL over one company's marts in the browser. */
  query(org: string, sql: string): Promise<Row[]>;
  /** The pipeline's latest runs, for Settings. Rejects with AccessDenied for members. */
  health(org: string): Promise<Health>;
  /** Client deployments only: end the session. */
  signOut?(): void;
}
