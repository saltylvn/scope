import { BrowserDataSource, type Fetch } from "./browser";
import type { ArrowConnection } from "./engine";
import type {
  AgentInfo,
  AgentsView,
  Company,
  Decision,
  Goal,
  Health,
  HoursSaved,
  Insights,
  MetricDef,
  ProposedAction,
  Readiness,
  SlackView,
  Review,
  SettingsView,
  Snapshot,
} from "./types";

interface DemoAgents {
  agents: AgentInfo[];
  pending: ProposedAction[];
  note: string;
}

/** Hours saved from approved actions: plain sums, as `scope_agents.hours` computes them. */
export function sumHours(actions: ProposedAction[]): HoursSaved {
  const by_agent: HoursSaved["by_agent"] = {};
  for (const a of actions) {
    if (a.status !== "approved" && a.status !== "executed") continue;
    const row = (by_agent[a.agent_id] ??= { items: 0, minutes: 0 });
    row.items += 1;
    row.minutes += a.minutes_saved;
  }
  const total = Object.values(by_agent).reduce((n, r) => n + r.minutes, 0);
  return { by_agent, total_minutes: total, total_hours: Math.round((total / 60) * 100) / 100 };
}

type GoalStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;
const sameGoal = (a: Goal, b: Goal) => a.period === b.period && a.metric === b.metric && a.owner_id === b.owner_id;

/**
 * The public demo: static JSON and Arrow files under `base` (`/demo` on CloudFront), queried in
 * the visitor's browser. `connect` opens a DuckDB connection; it is called once.
 */
export class DemoDataSource extends BrowserDataSource {
  readonly kind = "demo";

  constructor(
    private readonly base: string,
    connect: () => Promise<() => Promise<ArrowConnection>>,
    fetchFn?: Fetch,
    /** Where a visitor's goals are kept: this browser only. Nothing is sent anywhere. */
    private readonly storage: GoalStorage = globalThis.localStorage,
  ) {
    super(connect, fetchFn);
  }

  private saved(org: string): Goal[] {
    try {
      const parsed: unknown = JSON.parse(this.storage.getItem(`scope-goals:${org}`) ?? "[]");
      return Array.isArray(parsed) ? (parsed as Goal[]) : [];
    } catch {
      return [];
    }
  }

  /** The demo's goals: the built goal, replaced by any the visitor saved in this browser. */
  private async goals(org: string): Promise<Goal[]> {
    const built = (await this.snapshot(org)).goals ?? [];
    const saved = this.saved(org);
    return [...built.filter((b) => !saved.some((s) => sameGoal(s, b))), ...saved];
  }

  async settings(org: string): Promise<SettingsView> {
    const snapshot = await this.snapshot(org);
    return {
      goals: await this.goals(org),
      settings: snapshot.settings ?? {
        time_zone: "America/Los_Angeles",
        lead_response: { target_minutes: 60, business_days: [1, 2, 3, 4, 5], day_start: "09:00", day_end: "17:00" },
      },
      can_edit_goals: true,
      can_edit_settings: false,
      note: "In the demo, a goal you save is kept in this browser only.",
    };
  }

  async saveGoal(org: string, goal: Goal): Promise<Goal[]> {
    if (!(goal.target > 0) || !/^\d{4}-Q[1-4]$/.test(goal.period)) throw new Error("not a valid goal");
    const built = (await this.snapshot(org)).goals ?? [];
    const others = this.saved(org).filter((s) => !sameGoal(s, goal));
    // Saving the built goal again is "back to the demo goal": nothing to keep.
    const isBuilt = built.some((b) => sameGoal(b, goal) && b.target === goal.target);
    const next = isBuilt ? others : [...others, goal];
    if (next.length) this.storage.setItem(`scope-goals:${org}`, JSON.stringify(next));
    else this.storage.removeItem(`scope-goals:${org}`);
    return this.goals(org);
  }

  private decisions(org: string): Record<string, "approved" | "rejected"> {
    try {
      const parsed: unknown = JSON.parse(this.storage.getItem(`scope-decisions:${org}`) ?? "{}");
      return parsed && typeof parsed === "object" ? (parsed as Record<string, "approved" | "rejected">) : {};
    } catch {
      return {};
    }
  }

  private switches(org: string): Record<string, boolean> {
    try {
      const parsed: unknown = JSON.parse(this.storage.getItem(`scope-agent-switches:${org}`) ?? "{}");
      return parsed && typeof parsed === "object" ? (parsed as Record<string, boolean>) : {};
    } catch {
      return {};
    }
  }

  /** The demo's agent output, built with models off; decisions are kept in this browser only. */
  async agents(org: string): Promise<AgentsView> {
    const built = await this.json<DemoAgents>(`${encodeURIComponent(org)}/agents.json`);
    const decided = this.decisions(org);
    const switches = this.switches(org);
    const all = built.pending.map((a): ProposedAction => {
      const status = decided[a.id];
      return status ? { ...a, status, decided_by: "you, in this browser" } : { ...a, status: "pending" };
    });
    return {
      agents: built.agents.map((a) => {
        const on = switches[a.id];
        return on === undefined ? a : { ...a, enabled: on };
      }),
      pending: all.filter((a) => a.status === "pending"),
      decided: all.filter((a) => a.status !== "pending"),
      hours_saved: sumHours(all),
      can_decide: true,
      note: built.note,
    };
  }

  async decide(org: string, id: string, decision: Decision): Promise<AgentsView> {
    const next = { ...this.decisions(org), [id]: decision === "approve" ? "approved" : "rejected" };
    this.storage.setItem(`scope-decisions:${org}`, JSON.stringify(next));
    return this.agents(org);
  }

  /** Switches are kept in this browser only; the demo's output was built once and stays as is. */
  async setAgent(org: string, id: string, enabled: boolean): Promise<AgentsView> {
    const next = { ...this.switches(org), [id]: enabled };
    this.storage.setItem(`scope-agent-switches:${org}`, JSON.stringify(next));
    return this.agents(org);
  }

  private async json<T>(path: string): Promise<T> {
    const res = await this.fetchFn(`${this.base}/${path}`);
    if (!res.ok) throw new Error(`${path}: ${res.status}`);
    return (await res.json()) as T;
  }

  companies() {
    return this.json<Company[]>("companies.json");
  }

  async metrics() {
    return (await this.json<{ metrics: MetricDef[] }>("metrics.json")).metrics;
  }

  snapshot(org: string) {
    return this.json<Snapshot>(`${encodeURIComponent(org)}/snapshot.json`);
  }

  health(org: string) {
    return this.json<Health>(`${encodeURIComponent(org)}/health.json`);
  }

  reviews(org: string) {
    return this.json<Review[]>(`${encodeURIComponent(org)}/reviews.json`);
  }

  insights(org: string) {
    return this.json<Insights>(`${encodeURIComponent(org)}/insights.json`);
  }

  readiness(org: string) {
    return this.json<Readiness>(`${encodeURIComponent(org)}/readiness.json`);
  }

  slack(org: string) {
    return this.json<SlackView>(`${encodeURIComponent(org)}/slack.json`);
  }

  protected async martUrls(org: string, snapshot: Snapshot) {
    const at = (name: string) => `${this.base}/${encodeURIComponent(org)}/marts/${name}.arrow`;
    return Object.fromEntries(snapshot.marts.map((name) => [name, at(name)]));
  }
}
