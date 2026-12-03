/// <reference types="vitest/config" />
/* global process */
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig, type Plugin } from "vite";

// Two builds of one app: the public demo (default) and a client deployment (`--mode client`,
// build plan 3.8), which signs people in and reads the API. These are public settings, not secrets.
const BUILDS = {
  demo: {
    VITE_SCOPE_MODE: "demo",
    VITE_SCOPE_TITLE: "Scope · Demo",
    VITE_SCOPE_DESCRIPTION: "Scope: an elevated view of a small business. Public demo on generated data.",
    // Link previews need an absolute image URL. Change this if the demo moves to its own domain.
    VITE_SCOPE_SITE_URL: "https://d2xvb8ftrwrxk8.cloudfront.net",
  },
  client: {
    VITE_SCOPE_MODE: "client",
    VITE_SCOPE_TITLE: "Scope",
    VITE_SCOPE_DESCRIPTION: "Scope: an elevated view of your business.",
  },
};

/** Link-preview tags (Open Graph and X) for the public demo only: a client deployment is private,
 * so it gets none. The card image is public/og.png, drawn from scripts/social/preview.html. */
function socialTags(enabled: boolean): Plugin {
  return {
    name: "scope-social-tags",
    transformIndexHtml() {
      if (!enabled) return [];
      const site = (process.env.VITE_SCOPE_SITE_URL ?? "").replace(/\/$/, "");
      const title = "Scope: an elevated view of a small business";
      const description =
        "Pipeline pace, speed-to-lead, client health and AI readiness, from the CRM you already use. Live demo on generated data.";
      const meta = (attr: "property" | "name", key: string, content: string) => ({
        tag: "meta",
        attrs: { [attr]: key, content }, // Vite escapes attribute values
        injectTo: "head" as const,
      });
      return [
        meta("property", "og:type", "website"),
        meta("property", "og:site_name", "Scope"),
        meta("property", "og:title", title),
        meta("property", "og:description", description),
        ...(site ? [meta("property", "og:url", `${site}/`), meta("property", "og:image", `${site}/og.png`)] : []),
        meta("property", "og:image:width", "1200"),
        meta("property", "og:image:height", "630"),
        meta("property", "og:image:alt", "Scope: pace against this quarter's goal, first reply time, clients at risk and AI readiness"),
        meta("name", "twitter:card", "summary_large_image"),
        meta("name", "twitter:title", title),
        meta("name", "twitter:description", description),
        ...(site ? [meta("name", "twitter:image", `${site}/og.png`)] : []),
      ];
    },
  };
}

export default defineConfig(({ mode }) => {
  for (const [key, value] of Object.entries(mode === "client" ? BUILDS.client : BUILDS.demo)) {
    process.env[key] ??= value;
  }
  return {
    plugins: [react(), tailwindcss(), socialTags(mode !== "client")],
    build: {
      target: "es2022",
      // DuckDB-Wasm's engine is large by nature; it is loaded lazily and served compressed.
      chunkSizeWarningLimit: 1500,
    },
    test: {
      environment: "jsdom",
      include: ["src/**/*.test.{ts,tsx}"],
    },
  };
});
