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
/** A reviewed question answered by rules (6.3), from data/ask/questions.yaml. */
export interface AskRule {
  id: string;
  label: string;
  unit: Unit;
  kind: "value" | "list";
  figure: "first" | "count" | null;
  period: string;
  match: string[][];
  sql: string;
}

/** An ask-your-data answer: the figure, the period and the query, or why there is none. */
export interface AskAnswer {
  answered: boolean;
  question: string;
  source: "rules" | "model" | "none" | "capped";
  text?: string;
  rule?: string;
  label?: string;
  unit?: Unit;
  figure?: number | null;
  period?: string;
  sql?: string;
  columns?: string[];
  rows?: unknown[][];
}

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
  /** Agents, the approval queue and hours saved (Phase 5). */
  agents(org: string): Promise<AgentsView>;
  /** Approve or reject a proposed action. Rejects with AccessDenied for members. */
  decide(org: string, id: string, decision: Decision): Promise<AgentsView>;
  /** Turn an agent on or off. Rejects with AccessDenied for anyone but the owner. */
  setAgent(org: string, id: string, enabled: boolean): Promise<AgentsView>;
  /** Answer a question from the data: reviewed questions by rules, in the browser (6.3). */
  ask(org: string, question: string): Promise<AskAnswer>;
  /** What Scope's Slack app sent, recorded for the demo (7.8). Null where there is none. */
  slack(org: string): Promise<SlackView | null>;
  /** Client deployments only: end the session. */
  signOut?(): void;
}

/** A change an agent proposes; nothing happens until a person approves it (Phase 5, design 9.3). */
export interface ProposedAction {
  id: string;
  kind: "create_task" | "draft_email" | "update_close_date" | "notify_owner";
  target: { type: string; id: string; name: string };
  title: string;
  preview: string;
  reason: string;
  agent_id: string;
  minutes_saved: number;
  status?: "pending" | "approved" | "rejected" | "executed" | "failed";
  decided_by?: string;
  decided_at?: string;
}

export interface AgentRun {
  outcome: "model" | "rules" | "fallback" | "off";
  text: string;
  reason: string;
  proposals: number;
  cost_usd: number;
}

export interface AgentInfo {
  id: string;
  name: string;
  persona: string;
  purpose: string;
  trigger: string;
  mode: "agent" | "rules";
  autonomy: "suggest" | "act_with_approval" | "act_automatically";
  model_tier: "small" | "main";
  enabled: boolean;
  minutes_saved_per_action: number;
  latest_run: AgentRun | null;
}

export interface HoursSaved {
  by_agent: Record<string, { items: number; minutes: number }>;
  total_minutes: number;
  total_hours: number;
}

export type Decision = "approve" | "reject";

/** The Agents and Approvals screens' data (build plan 5.5, 5.9, 5.10). */
export interface AgentsView {
  agents: AgentInfo[];
  pending: ProposedAction[];
  decided: ProposedAction[];
  hours_saved: HoursSaved;
  can_decide: boolean;
  note?: string;
}

/** A Block Kit block as Scope sends it (scope_slack/blocks.py): only these three kinds. */
export type SlackBlock =
  | { type: "section"; text: { type: "mrkdwn"; text: string } }
  | { type: "context"; elements: { type: "mrkdwn"; text: string }[] }
  | {
      type: "actions";
      block_id?: string;
      elements: { type: "button"; action_id: string; text: { type: "plain_text"; text: string }; value: string; style?: string }[];
    };

export interface SlackMessage {
  ts: string;
  persona: string;
  icon: string;
  text: string;
  blocks: SlackBlock[];
  person?: boolean;
  edited?: boolean;
  /** Replies; absent on a reply itself. */
  thread?: SlackMessage[];
}

/** The demo's Slack channel (7.8): the real worker's output for one company. */
export interface SlackView {
  as_of: string;
  time_zone: string;
  channel: string;
  models: "off" | "on";
  note: string;
  methods: string[];
  messages: SlackMessage[];
}
