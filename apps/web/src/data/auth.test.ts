import { describe, expect, it } from "vitest";

import { Auth, challengeFor, claims } from "./auth";

const CONFIG = { region: "us-west-2", userPoolId: "us-west-2_x", clientId: "abc", authDomain: "scope.auth.example" };

function memoryStorage(): Storage {
  const m = new Map<string, string>();
  return {
    get length() { return m.size; },
    clear: () => m.clear(),
    getItem: (k) => m.get(k) ?? null,
    key: (i) => [...m.keys()][i] ?? null,
    removeItem: (k) => void m.delete(k),
    setItem: (k, v) => void m.set(k, v),
  };
}

const b64 = (o: object) => btoa(JSON.stringify(o)).replace(/=+$/, "");
const jwt = (c: object) => `h.${b64(c)}.s`;

describe("sign-in (PKCE)", () => {
  it("hashes the verifier as RFC 7636 specifies", async () => {
    expect(await challengeFor("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk")).toBe(
      "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM",
    );
  });

  it("sends the browser to the hosted page with a challenge and comes back with tokens", async () => {
    const storage = memoryStorage();
    let sent: URLSearchParams | null = null;
    const fetchFn = (async (_url: RequestInfo | URL, init?: RequestInit) => {
      sent = init?.body as URLSearchParams;
      return new Response(
        JSON.stringify({ access_token: "ACCESS", id_token: jwt({ email: "pat@example.com", "cognito:groups": ["owner"] }), expires_in: 3600 }),
      );
    }) as typeof fetch;
    const auth = new Auth(CONFIG, "https://app.example", storage, fetchFn);
    const url = new URL(await auth.signInUrl("/acme/settings"));
    expect(url.origin + url.pathname).toBe("https://scope.auth.example/oauth2/authorize");
    expect(url.searchParams.get("code_challenge_method")).toBe("S256");
    expect(url.searchParams.get("redirect_uri")).toBe("https://app.example/auth/callback");
    const state = url.searchParams.get("state")!;

    const next = await auth.completeSignIn(`https://app.example/auth/callback?code=C&state=${state}`);
    expect(next).toBe("/acme/settings");
    expect(sent!.get("code_verifier")).toBeTruthy();
    expect(await challengeFor(sent!.get("code_verifier")!)).toBe(url.searchParams.get("code_challenge"));
    expect(auth.token()).toBe("ACCESS");
    expect(auth.person()).toEqual({ email: "pat@example.com", groups: ["owner"] });
    expect(auth.token(Date.now() + 3600_000)).toBeNull();
  });

  it("refuses a callback whose state does not match", async () => {
    const auth = new Auth(CONFIG, "https://app.example", memoryStorage(), (async () => new Response("{}")) as typeof fetch);
    await auth.signInUrl();
    await expect(auth.completeSignIn("https://app.example/auth/callback?code=C&state=forged")).rejects.toThrow(/verified/);
  });

  it("only returns to a path on this site", async () => {
    const storage = memoryStorage();
    const fetchFn = (async () => new Response(JSON.stringify({ access_token: "A", id_token: jwt({}), expires_in: 60 }))) as typeof fetch;
    const auth = new Auth(CONFIG, "https://app.example", storage, fetchFn);
    const state = new URL(await auth.signInUrl("//evil.example")).searchParams.get("state");
    expect(await auth.completeSignIn(`https://app.example/auth/callback?code=C&state=${state}`)).toBe("/");
  });

  it("reads claims without trusting them", () => {
    expect(claims(jwt({ sub: "u1" }))).toEqual({ sub: "u1" });
  });
});
