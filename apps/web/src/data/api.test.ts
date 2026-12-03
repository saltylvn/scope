import { describe, expect, it, vi } from "vitest";

import { ApiDataSource, NoDataYet, SignInRequired } from "./api";
import type { Auth } from "./auth";
import { AccessDenied } from "./types";

function source(responses: Record<string, Response>, token: string | null = "T") {
  const auth = { token: () => token, signOutUrl: () => "/" } as unknown as Auth;
  const seen: { url: string; headers?: HeadersInit }[] = [];
  const fetchFn = async (url: string, init?: RequestInit) => {
    seen.push({ url, headers: init?.headers });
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
});
