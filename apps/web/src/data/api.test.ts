import { describe, expect, it, vi } from "vitest";

import { ApiDataSource, NoDataYet, sha256Hex, SignInRequired } from "./api";
import type { Auth } from "./auth";
import { AccessDenied } from "./types";

function source(responses: Record<string, Response>, token: string | null = "T") {
  const auth = { token: () => token, signOutUrl: () => "/" } as unknown as Auth;
  const seen: { url: string; headers?: HeadersInit; method?: string; body?: string }[] = [];
  const fetchFn = async (url: string, init?: RequestInit) => {
    seen.push({ url, headers: init?.headers, method: init?.method, body: init?.body as string | undefined });
    return responses[url]?.clone() ?? new Response("{}", { status: 404 });
  };
  const onSignIn = vi.fn();
  const connect = async () => async () => ({ query: async () => ({}) as never, insertArrowFromIPCStream: async () => {} });
  return { api: new ApiDataSource(auth, connect, fetchFn, onSignIn), seen, onSignIn };
}

describe("ApiDataSource (client deployment)", () => {
  it("sends the token in X-Scope-Token, not Authorization", async () => {
    const { api, seen } = source({ "/api/snapshot": new Response(JSON.stringify({ as_of: "2026-12-02", marts: [], metrics: {} })) });
    expect((await api.snapshot()).as_of).toBe("2026-12-02");
    expect(seen[0]!.headers).toEqual({ "X-Scope-Token": "T" });
  });

  it("an expired session goes back to sign-in", async () => {
    const { api, onSignIn } = source({ "/api/me": new Response("{}", { status: 401 }), "/api/snapshot": new Response("{}", { status: 401 }) });
    await expect(api.snapshot()).rejects.toBeInstanceOf(SignInRequired);
    expect(onSignIn).toHaveBeenCalledOnce();
  });

  it("no token at all never calls the API", async () => {
    const { api, seen, onSignIn } = source({}, null);
    await expect(api.companies()).rejects.toBeInstanceOf(SignInRequired);
    expect(seen).toEqual([]);
    expect(onSignIn).toHaveBeenCalledOnce();
  });

  it("a role that is not allowed is AccessDenied", async () => {
    const { api } = source({ "/api/health": new Response("{}", { status: 403 }) });
    await expect(api.health()).rejects.toBeInstanceOf(AccessDenied);
  });

  it("503 means the pipeline has not run yet", async () => {
    const { api } = source({ "/api/insights": new Response("{}", { status: 503 }) });
    await expect(api.insights()).rejects.toBeInstanceOf(NoDataYet);
  });

  it("a goal is a PUT whose body hash CloudFront can sign", async () => {
    const goals = [{ period: "2026-Q4", metric: "won_revenue", target: 300000, owner_id: null }];
    const { api, seen } = source({ "/api/goals": new Response(JSON.stringify({ goals })) });
    expect(await api.saveGoal("acme", goals[0]!)).toEqual(goals);
    const sent = seen[0]!;
    expect(sent.method).toBe("PUT");
    expect(JSON.parse(sent.body!)).toEqual({ period: "2026-Q4", metric: "won_revenue", target: 300000 });
    const headers = sent.headers as Record<string, string>;
    expect(headers["x-amz-content-sha256"]).toBe(await sha256Hex(sent.body!));
    expect(await sha256Hex("")).toBe("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  });

  it("a rejected write says why", async () => {
    const { api } = source({ "/api/goals": new Response(JSON.stringify({ error: "target: must be above 0" }), { status: 400 }) });
    await expect(api.saveGoal("acme", { period: "2026-Q4", metric: "won_revenue", target: 1, owner_id: null })).rejects.toThrow("target: must be above 0");
  });

  it("switching an agent is a PUT to /api/agents, then a fresh read", async () => {
    const { api, seen } = source({
      "/api/agents": new Response(JSON.stringify({ agents: [], hours_saved: { by_agent: {}, total_minutes: 0, total_hours: 0 } })),
      "/api/actions": new Response(JSON.stringify({ pending: [], decided: [] })),
    });
    const view = await api.setAgent("acme", "lead_watch", false);
    expect(view.agents).toEqual([]);
    expect(seen[0]!.method).toBe("PUT");
    expect(seen[0]!.url).toBe("/api/agents");
    expect(JSON.parse(seen[0]!.body!)).toEqual({ agent: "lead_watch", enabled: false });
  });

  it("a lead switching an agent gets AccessDenied (owner only)", async () => {
    const { api } = source({ "/api/agents": new Response("{}", { status: 403 }) });
    await expect(api.setAgent("acme", "lead_watch", false)).rejects.toBeInstanceOf(AccessDenied);
  });
});
