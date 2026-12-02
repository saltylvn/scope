/// <reference types="vitest/config" />
/* global process */
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

// Two builds of one app: the public demo (default) and a client deployment (`--mode client`,
// build plan 3.8), which signs people in and reads the API. These are public settings, not secrets.
const BUILDS = {
  demo: {
    VITE_SCOPE_MODE: "demo",
    VITE_SCOPE_TITLE: "Scope · Demo",
    VITE_SCOPE_DESCRIPTION: "Scope: an elevated view of a small business. Public demo on generated data.",
  },
  client: {
    VITE_SCOPE_MODE: "client",
    VITE_SCOPE_TITLE: "Scope",
    VITE_SCOPE_DESCRIPTION: "Scope: an elevated view of your business.",
  },
};

export default defineConfig(({ mode }) => {
  for (const [key, value] of Object.entries(mode === "client" ? BUILDS.client : BUILDS.demo)) {
    process.env[key] ??= value;
  }
  return {
    plugins: [react(), tailwindcss()],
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
