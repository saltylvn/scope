import { type ArrowConnection, type CompanyDb, openCompany } from "./engine";
import type { Company, DataSource, MetricDef, Row, Snapshot } from "./types";

type Fetch = (url: string) => Promise<Response>;

/**
 * The public demo: static JSON and Arrow files under `base` (`/demo` on CloudFront), queried in
 * the visitor's browser. `connect` opens a DuckDB connection; it is called once per company.
 */
export class DemoDataSource implements DataSource {
  readonly kind = "demo";
  private dbs = new Map<string, Promise<CompanyDb>>();
  private connector: Promise<() => Promise<ArrowConnection>> | null = null;

  constructor(
    private readonly base: string,
    private readonly connect: () => Promise<() => Promise<ArrowConnection>>,
    private readonly fetchFn: Fetch = (url) => fetch(url),
  ) {}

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
    const marts = await Promise.all(
      snapshot.marts.map(async (name) => {
        const res = await this.fetchFn(`${this.base}/${encodeURIComponent(org)}/marts/${name}.arrow`);
        if (!res.ok) throw new Error(`${org}/${name}: ${res.status}`);
        return { name, bytes: new Uint8Array(await res.arrayBuffer()) };
      }),
    );
    return openCompany(await connection(), org, marts);
  }

  async query(org: string, sql: string): Promise<Row[]> {
    return (await this.company(org)).query(sql);
  }
}
