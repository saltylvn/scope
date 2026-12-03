import type { Auth } from "./auth";
import { BrowserDataSource, type Fetch } from "./browser";
import type { ArrowConnection } from "./engine";
import { AccessDenied, type Company, type Health, type Insights, type MetricDef, type Review, type Snapshot } from "./types";

/** Raised when the API says the token is missing or no longer valid; the app signs in again. */
export class SignInRequired extends Error {}

/** 503 from the API: the nightly pipeline has not produced this yet (a new deployment). */
export class NoDataYet extends Error {}

/**
 * A client deployment (build plan 3.8): the same screens, fed by the API behind CloudFront.
 * The API returns small JSON files and five-minute links to the marts; DuckDB-Wasm loads the
 * marts in the browser exactly as in the demo. One deployment is one company.
 */
export class ApiDataSource extends BrowserDataSource {
  readonly kind = "client";

  constructor(
    private readonly auth: Auth,
    connect: () => Promise<() => Promise<ArrowConnection>>,
    fetchFn?: Fetch,
    /** Called when the session has ended, before the error is thrown (the app goes to sign-in). */
    private readonly onSignInRequired: () => void = () => {},
  ) {
    super(connect, fetchFn);
  }

  private expired(): never {
    this.onSignInRequired();
    throw new SignInRequired("Please sign in again.");
  }

  private async get<T>(path: string): Promise<T> {
    const token = this.auth.token();
    if (!token) this.expired();
    const res = await this.fetchFn(`/api/${path}`, { headers: { "X-Scope-Token": token } });
    if (res.status === 401) this.expired();
    if (res.status === 403) throw new AccessDenied("Your role does not include this.");
    if (res.status === 503) throw new NoDataYet("No data yet: the nightly pipeline has not run.");
    if (!res.ok) throw new Error(`${path}: ${res.status}`);
    return (await res.json()) as T;
  }

  async companies() {
    const list = await this.get<{ org_id: string; company_name: string; source_system?: string }[]>("companies");
    return list.map((c): Company => ({ source_system: "", ...c }));
  }

  async metrics() {
    return (await this.get<{ metrics: MetricDef[] }>("metrics")).metrics;
  }

  // One deployment is one company, so the org is not needed in the request.
  snapshot() {
    return this.get<Snapshot>("snapshot");
  }

  health() {
    return this.get<Health>("health");
  }

  reviews() {
    return this.get<Review[]>("reviews");
  }

  insights() {
    return this.get<Insights>("insights");
  }

  signOut() {
    window.location.assign(this.auth.signOutUrl());
  }

  protected async martUrls() {
    return (await this.get<{ marts: Record<string, string> }>("marts")).marts;
  }
}
