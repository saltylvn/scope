import "./styles.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { ApiDataSource } from "./data/api";
import { Auth, type AuthConfig } from "./data/auth";
import { connectDuckDb } from "./data/duckdb";
import { DemoDataSource } from "./data/demo";
import type { DataSource } from "./data/types";

/**
 * The same app serves the public demo and a client deployment (build plan 3.8). The build
 * chooses: `VITE_SCOPE_MODE=client` signs people in and reads the API; anything else is the demo.
 */
async function dataSource(): Promise<DataSource | null> {
  if (import.meta.env.VITE_SCOPE_MODE !== "client") return new DemoDataSource("/demo", connectDuckDb);

  const config = (await (await fetch("/api/config")).json()) as AuthConfig;
  const auth = new Auth(config);
  const signIn = async () => window.location.assign(await auth.signInUrl(window.location.pathname));
  if (window.location.pathname === "/auth/callback") {
    window.history.replaceState(null, "", await auth.completeSignIn(window.location.href));
  }
  if (!auth.token()) {
    await signIn();
    return null;
  }
  return new ApiDataSource(auth, connectDuckDb, undefined, () => void signIn());
}

const root = createRoot(document.getElementById("root")!);
dataSource().then(
  (source) =>
    source &&
    root.render(
      <StrictMode>
        <App source={source} />
      </StrictMode>,
    ),
  (error: unknown) =>
    root.render(
      <p style={{ padding: "1.5rem" }}>{error instanceof Error ? error.message : "Scope could not start."}</p>,
    ),
);
