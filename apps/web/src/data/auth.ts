/**
 * Sign-in for a client deployment (build plan 3.6, 3.8): Cognito's hosted page with the
 * authorization-code flow and PKCE, which is the standard for browser apps with no secret.
 *
 * 1. `startSignIn` makes a one-time verifier, keeps it in sessionStorage, and sends the browser
 *    to the sign-in page with its hash.
 * 2. Cognito sends the browser back to /auth/callback?code=...&state=...
 * 3. `completeSignIn` checks the state and trades the code plus the verifier for tokens.
 *
 * Tokens live in sessionStorage: they survive a reload but not closing the tab, and are never in
 * localStorage. The access token is sent to the API in the X-Scope-Token header.
 */

export interface AuthConfig {
  region: string;
  userPoolId: string;
  clientId: string;
  authDomain: string;
}

interface Tokens {
  access: string;
  id: string;
  expiresAt: number;
}

const TOKENS = "scope.tokens";
const PENDING = "scope.signin";
const SCOPES = "openid email profile";

function base64url(bytes: Uint8Array): string {
  let s = "";
  for (const b of bytes) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function random(bytes = 32): string {
  return base64url(crypto.getRandomValues(new Uint8Array(bytes)));
}

export async function challengeFor(verifier: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
  return base64url(new Uint8Array(digest));
}

/** The claims in a JWT, without checking it: the API checks every token it receives. */
export function claims(token: string): Record<string, unknown> {
  const part = token.split(".")[1] ?? "";
  const json = atob(part.replace(/-/g, "+").replace(/_/g, "/"));
  return JSON.parse(json) as Record<string, unknown>;
}

export class Auth {
  constructor(
    readonly config: AuthConfig,
    private readonly origin: string = window.location.origin,
    private readonly storage: Storage = window.sessionStorage,
    private readonly fetchFn: typeof fetch = (input, init) => fetch(input, init),
  ) {}

  get redirectUri() {
    return `${this.origin}/auth/callback`;
  }

  private get base() {
    return `https://${this.config.authDomain}`;
  }

  /** The access token, or null when signed out or within a minute of expiry. */
  token(now = Date.now()): string | null {
    const raw = this.storage.getItem(TOKENS);
    if (!raw) return null;
    const tokens = JSON.parse(raw) as Tokens;
    return tokens.expiresAt - 60_000 > now ? tokens.access : null;
  }

  /** The signed-in person's email and groups, from the id token. */
  person(): { email: string; groups: string[] } | null {
    const raw = this.storage.getItem(TOKENS);
    if (!raw) return null;
    const c = claims((JSON.parse(raw) as Tokens).id);
    return { email: String(c.email ?? ""), groups: (c["cognito:groups"] as string[]) ?? [] };
  }

  /** The address of the sign-in page; the caller navigates there. */
  async signInUrl(returnTo = "/"): Promise<string> {
    const verifier = random(48);
    const state = random(16);
    this.storage.setItem(PENDING, JSON.stringify({ verifier, state, returnTo }));
    const params = new URLSearchParams({
      response_type: "code",
      client_id: this.config.clientId,
      redirect_uri: this.redirectUri,
      scope: SCOPES,
      state,
      code_challenge_method: "S256",
      code_challenge: await challengeFor(verifier),
    });
    return `${this.base}/oauth2/authorize?${params}`;
  }

  /** Finish signing in from the callback URL. Returns where to go next. */
  async completeSignIn(url: string): Promise<string> {
    const params = new URL(url).searchParams;
    const pending = this.storage.getItem(PENDING);
    this.storage.removeItem(PENDING);
    if (!pending) throw new Error("No sign-in was started in this tab.");
    const { verifier, state, returnTo } = JSON.parse(pending) as Record<string, string>;
    if (params.get("error")) throw new Error(params.get("error_description") ?? "Sign-in failed.");
    if (!params.get("code") || params.get("state") !== state) throw new Error("Sign-in could not be verified.");
    const res = await this.fetchFn(`${this.base}/oauth2/token`, {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        grant_type: "authorization_code",
        client_id: this.config.clientId,
        code: params.get("code")!,
        redirect_uri: this.redirectUri,
        code_verifier: verifier!,
      }),
    });
    if (!res.ok) throw new Error(`Sign-in failed (${res.status}).`);
    const body = (await res.json()) as { access_token: string; id_token: string; expires_in: number };
    const tokens: Tokens = {
      access: body.access_token,
      id: body.id_token,
      expiresAt: Date.now() + body.expires_in * 1000,
    };
    this.storage.setItem(TOKENS, JSON.stringify(tokens));
    return returnTo?.startsWith("/") && !returnTo.startsWith("//") ? returnTo : "/";
  }

  /** Forget the tokens and return the address that ends the hosted session too. */
  signOutUrl(): string {
    this.storage.removeItem(TOKENS);
    const params = new URLSearchParams({ client_id: this.config.clientId, logout_uri: `${this.origin}/` });
    return `${this.base}/logout?${params}`;
  }
}
