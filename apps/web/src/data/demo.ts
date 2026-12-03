import { BrowserDataSource, type Fetch } from "./browser";
import type { ArrowConnection } from "./engine";
import type { Company, Goal, Health, Insights, MetricDef, Readiness, Review, SettingsView, Snapshot } from "./types";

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

  protected async martUrls(org: string, snapshot: Snapshot) {
    const at = (name: string) => `${this.base}/${encodeURIComponent(org)}/marts/${name}.arrow`;
    return Object.fromEntries(snapshot.marts.map((name) => [name, at(name)]));
  }
}
