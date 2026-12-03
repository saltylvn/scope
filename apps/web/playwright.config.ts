import { defineConfig, devices } from "@playwright/test";

/**
 * The demo in real browsers. Apple devices come first: the owner and most visitors use Safari on
 * iPhone, iPad and Mac. WebKit is Safari's engine; Playwright's WebKit is close to Safari, not
 * identical, so a check on a real iPhone is still part of each release (STATUS records it).
 *
 * Locally only Chromium may be installed: `E2E_BROWSERS=chromium` runs the Chromium projects.
 * CI installs all three engines and runs everything.
 */
const ALL = [
  { name: "iphone-safari", use: { ...devices["iPhone 15 Pro"] } },
  { name: "ipad-safari", use: { ...devices["iPad Pro 11"] } },
  { name: "mac-safari", use: { ...devices["Desktop Safari"] } },
  { name: "mac-chrome", use: { ...devices["Desktop Chrome"] } },
  { name: "android-chrome", use: { ...devices["Pixel 7"] } },
  { name: "desktop-firefox", use: { ...devices["Desktop Firefox"] } },
];

const only = process.env.E2E_BROWSERS?.split(",");
const projects = only
  ? ALL.filter((p) => only.includes(p.use.defaultBrowserType ?? "chromium"))
  : ALL;

export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  fullyParallel: true,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: "http://localhost:4173", trace: "off" },
  projects,
  webServer: {
    command: "pnpm exec vite preview --port 4173 --strictPort",
    url: "http://localhost:4173",
    reuseExistingServer: !process.env.CI,
  },
});
