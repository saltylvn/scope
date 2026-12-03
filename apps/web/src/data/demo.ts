import { BrowserDataSource, type Fetch } from "./browser";
import type { ArrowConnection } from "./engine";
import type { Company, Health, Insights, MetricDef, Review, Snapshot } from "./types";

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
  ) {
    super(connect, fetchFn);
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

  protected async martUrls(org: string, snapshot: Snapshot) {
    const at = (name: string) => `${this.base}/${encodeURIComponent(org)}/marts/${name}.arrow`;
    return Object.fromEntries(snapshot.marts.map((name) => [name, at(name)]));
  }
}
