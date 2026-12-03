import { type ArrowConnection, type CompanyDb, openCompany } from "./engine";
import type {
  AgentsView,
  Company,
  DataSource,
  Decision,
  Goal,
  Health,
  Insights,
  MetricDef,
  Readiness,
  Review,
  Row,
  SettingsView,
  Snapshot,
} from "./types";

export type Fetch = (url: string, init?: RequestInit) => Promise<Response>;

/**
 * What the demo and a client deployment share: each company's marts are fetched once, loaded
 * into its own DuckDB-Wasm schema, and queried in the browser. Subclasses say where the files
 * come from: static paths for the demo, short-lived links from the API for a client (3.8).
 */
export abstract class BrowserDataSource implements DataSource {
  abstract readonly kind: "demo" | "client";
  private dbs = new Map<string, Promise<CompanyDb>>();
  private connector: Promise<() => Promise<ArrowConnection>> | null = null;

  constructor(
    private readonly connect: () => Promise<() => Promise<ArrowConnection>>,
    protected readonly fetchFn: Fetch = (url, init) => fetch(url, init),
  ) {}

  abstract companies(): Promise<Company[]>;
  abstract metrics(): Promise<MetricDef[]>;
  abstract snapshot(org: string): Promise<Snapshot>;
  abstract health(org: string): Promise<Health>;
  abstract reviews(org: string): Promise<Review[]>;
  abstract insights(org: string): Promise<Insights>;
  abstract readiness(org: string): Promise<Readiness>;
  abstract settings(org: string): Promise<SettingsView>;
  abstract agents(org: string): Promise<AgentsView>;
  abstract decide(org: string, id: string, decision: Decision): Promise<AgentsView>;
  abstract setAgent(org: string, id: string, enabled: boolean): Promise<AgentsView>;
  abstract saveGoal(org: string, goal: Goal): Promise<Goal[]>;
  /** A URL to fetch each mart's Arrow file from, by mart name. */
  protected abstract martUrls(org: string, snapshot: Snapshot): Promise<Record<string, string>>;

  private company(org: string): Promise<CompanyDb> {
    let db = this.dbs.get(org);
    if (!db) {
      db = this.open(org);
      db.catch(() => this.dbs.delete(org));
      this.dbs.set(org, db);
    }
    return db;
  }

  private async open(org: string): Promise<CompanyDb> {
    this.connector ??= this.connect();
    const [connection, snapshot] = await Promise.all([this.connector, this.snapshot(org)]);
    const urls = await this.martUrls(org, snapshot);
    const marts = await Promise.all(
      snapshot.marts.map(async (name) => {
        const url = urls[name];
        if (!url) throw new Error(`no link for mart ${name}`);
        const res = await this.fetchFn(url);
        if (!res.ok) throw new Error(`${org}/${name}: ${res.status}`);
        return { name, bytes: new Uint8Array(await res.arrayBuffer()) };
      }),
    );
    return openCompany(await connection(), org, marts);
  }

  async query(org: string, sql: string): Promise<Row[]> {
    return (await this.company(org)).query(sql);
  }

  /** Metrics whose SQL reads the goals table, recomputed with `goals` (task 4.1). The SQL is
   * the catalogue's own, so a saved goal changes pace and the gap exactly as the pipeline will. */
  async withGoals(org: string, goals: Goal[]): Promise<Record<string, number | null>> {
    const [db, defs] = await Promise.all([this.company(org), this.metrics()]);
    await db.replaceGoals(goals);
    const out: Record<string, number | null> = {};
    for (const def of defs.filter((d) => /\bgoals\b/.test(d.sql))) {
      const [row] = await db.query(def.sql);
      const value = row?.value;
      out[def.id] = value === null || value === undefined ? null : Number(value);
    }
    return out;
  }
}
