/* global document, console, process */
// Take the README's two demo screenshots from a running build of the demo (light mode, Overview).
//   docs/images/demo-overview-mac.png      1440 × 900 at 2x
//   docs/images/demo-overview-iphone.png   393 × 852 at 3x
// Run from apps/web after `pnpm build && pnpm preview --port 4173`: `pnpm readme-shots`.
// SCOPE_DEMO_URL overrides the address (default http://localhost:4173).
import { resolve } from "node:path";
import { chromium } from "@playwright/test";

const base = process.env.SCOPE_DEMO_URL ?? "http://localhost:4173";
const org = "lumen-lark-creative";
const out = resolve(import.meta.dirname, "../../../docs/images");
const shots = [
  { file: "demo-overview-mac.png", viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 },
  { file: "demo-overview-iphone.png", viewport: { width: 393, height: 852 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true },
];

const browser = await chromium.launch();
for (const { file, ...options } of shots) {
  const context = await browser.newContext({ ...options, colorScheme: "light", reducedMotion: "reduce" });
  const tab = await context.newPage();
  await tab.goto(`${base}/${org}/overview`, { waitUntil: "networkidle" });
  await tab.getByText("Needs you this week").first().waitFor();
  await tab.evaluate(() => document.fonts.ready);
  await tab.waitForTimeout(500);
  await tab.screenshot({ path: resolve(out, file), type: "png" });
  await context.close();
  console.log(`${options.viewport.width}×${options.viewport.height} → ${file}`);
}
await browser.close();
