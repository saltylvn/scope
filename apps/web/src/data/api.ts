import type { Auth } from "./auth";
import { BrowserDataSource, type Fetch } from "./browser";
import type { ArrowConnection } from "./engine";
import {
  AccessDenied,
  type AgentInfo,
  type AgentsView,
  type Company,
  type Decision,
  type Goal,
  type Health,
  type HoursSaved,
  type Insights,
  type MetricDef,
  type OrgSettings,
  type ProposedAction,
  type Readiness,
  type SlackView,
  type Review,
  type SettingsView,
  type Snapshot,
} from "./types";

/** The SHA-256 of a request body, as hex: CloudFront origin access control signs it for the
 * function URL, and the API checks it again (CloudFront developer guide, checked 2026-12-03). */
export async function sha256Hex(body: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(body));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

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
    return this.send<T>(path);
  }

  private async put<T>(path: string, body: unknown): Promise<T> {
    const text = JSON.stringify(body);
    return this.send<T>(path, {
      method: "PUT",
      body: text,
      headers: { "content-type": "application/json", "x-amz-content-sha256": await sha256Hex(text) },
    });
  }

  private async send<T>(path: string, init: { method?: string; body?: string; headers?: Record<string, string> } = {}): Promise<T> {
    const token = this.auth.token();
    if (!token) this.expired();
    const res = await this.fetchFn(`/api/${path}`, { ...init, headers: { ...init.headers, "X-Scope-Token": token } });
    if (res.status === 401) this.expired();
    if (res.status === 400) throw new Error(((await res.json()) as { error?: string }).error ?? "Not accepted.");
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

  readiness() {
    return this.get<Readiness>("readiness");
  }

  /** A deployment posts in the client's own workspace; the recorded channel is demo-only. */
  async slack(): Promise<SlackView | null> {
    return null;
  }

  async agents(): Promise<AgentsView> {
    const [catalogue, queue] = await Promise.all([
      this.get<{ agents: AgentInfo[]; hours_saved: HoursSaved }>("agents"),
      this.get<{ pending: ProposedAction[]; decided: ProposedAction[] }>("actions"),
    ]);
    return { ...catalogue, ...queue, can_decide: true };
  }

  async decide(_org: string, id: string, decision: Decision): Promise<AgentsView> {
    await this.put("actions", { id, decision });
    return this.agents();
  }

  async setAgent(_org: string, id: string, enabled: boolean): Promise<AgentsView> {
    await this.put("agents", { agent: id, enabled });
    return this.agents();
  }

  settings() {
    return this.get<SettingsView>("settings");
  }

  async saveGoal(_org: string, goal: Goal) {
    const { period, metric, target } = goal;
    return (await this.put<{ goals: Goal[] }>("goals", { period, metric, target })).goals;
  }

  async saveSettings(_org: string, settings: OrgSettings) {
    return (await this.put<{ settings: OrgSettings }>("settings", settings)).settings;
  }

  signOut() {
    window.location.assign(this.auth.signOutUrl());
  }

  protected async martUrls() {
    return (await this.get<{ marts: Record<string, string> }>("marts")).marts;
  }
}
