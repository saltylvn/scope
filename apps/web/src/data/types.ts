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
  /** The quarter the goal metrics are for, e.g. "2026-Q4". */
  quarter?: string;
  /** The goals and settings the marts were built with (tasks 4.1, 4.3). */
  goals?: Goal[];
  settings?: OrgSettings;
}

/** One rule-based readiness check (task 4.6): `good` of `total` records pass, scored 0–100. */
export interface ReadinessCheck {
  id: string;
  area: string;
  good: number;
  total: number;
  rate: number;
  points: number;
  label: string;
  fix: string | null;
}

export interface ReadinessArea {
  id: string;
  label: string;
  score: number;
  status: "Ready" | "Needs work";
  holding_down: string | null;
  checks: ReadinessCheck[];
}

/** The AI readiness report (task 4.6, design §13), built by the pipeline from the readiness mart. */
export interface Readiness {
  as_of: string;
  score: number;
  status: "Ready" | "Needs work";
  summary: string;
  areas: ReadinessArea[];
  fixes: { check: string; area: string; fix: string }[];
  agents: { id: string; name: string; does: string; ready: boolean; why: string }[];
  threshold: number;
}

/** A company-wide revenue goal for one quarter (task 4.1). */
export interface Goal {
  period: string;
  metric: string;
  target: number;
  owner_id: string | null;
}

export interface LeadResponse {
  target_minutes: number;
  business_days: number[];
  day_start: string;
  day_end: string;
}

export interface OrgSettings {
  time_zone: string;
  lead_response: LeadResponse;
}

/** Settings as one person sees them: what is set, and what their role lets them change. */
export interface SettingsView {
  goals: Goal[];
  settings: OrgSettings;
  can_edit_goals: boolean;
  can_edit_settings: boolean;
  /** Demo only: where a change is kept. */
  note?: string;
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

/** One measure in a weekly review, compared with the week before and the 8-week average (4.7). */
export interface ReviewChange {
  measure: string;
  label: string;
  unit: Unit;
  value: number | null;
  previous: number | null;
  average: number | null;
  vs_average: number | null;
  direction: "up" | "down" | "flat";
  tone: "good" | "bad" | "neutral";
  score: number;
  headline: string;
}

export interface Review {
  week_start: string;
  week_end: string;
  summary: string;
  top: ReviewChange[];
  measures: ReviewChange[];
  /** Written by the briefing agent from Phase 5; null until then. */
  narrative: string | null;
}

/** An insight card written by the pipeline (design §8, task 4.5). */
export interface Insight {
  id: string;
  title: string;
  headline: string;
  /** The metric behind the number: its records open from the card. */
  metric: string | null;
  value: number | null;
  unit: Unit;
  trend: string | null;
  tone: "good" | "bad" | "warn" | "caution" | "info";
  status: string;
  next_step: string;
  /** The screen that holds the detail. */
  screen: string;
}

export interface Insights {
  as_of: string;
  cards: Insight[];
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
  /** The latest weekly reviews, newest first (4.7). */
  reviews(org: string): Promise<Review[]>;
  /** The insight cards from the latest pipeline run (4.5). */
  insights(org: string): Promise<Insights>;
  /** The latest AI readiness report (4.6). */
  readiness(org: string): Promise<Readiness>;
  /** Goals and settings, with what this person may change (4.1). */
  settings(org: string): Promise<SettingsView>;
  /** Save a company-wide goal; returns every goal. Rejects with AccessDenied for members. */
  saveGoal(org: string, goal: Goal): Promise<Goal[]>;
  /** Save org settings (owner only, client deployments). */
  saveSettings?(org: string, settings: OrgSettings): Promise<OrgSettings>;
  /** Recompute the metrics that read goals, with these goals in place of the built ones. */
  withGoals(org: string, goals: Goal[]): Promise<Record<string, number | null>>;
  /** Client deployments only: end the session. */
  signOut?(): void;
}
