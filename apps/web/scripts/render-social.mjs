/* global document, console */
// Render Scope's social preview card (scripts/social/preview.html) to PNG with Playwright.
//   public/og.png                    1200 × 630, the Open Graph / X card image served with the demo
//   docs/images/social-preview.png   1280 × 640, for the GitHub repository's social preview
// Run from apps/web: `pnpm social`. The images are committed; re-render after editing the HTML.
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { chromium } from "@playwright/test";

const here = import.meta.dirname;
const page = pathToFileURL(resolve(here, "social/preview.html")).href;
const outputs = [
  { file: resolve(here, "../public/og.png"), width: 1200, height: 630 },
  { file: resolve(here, "../../../docs/images/social-preview.png"), width: 1280, height: 640 },
];

const browser = await chromium.launch();
for (const { file, width, height } of outputs) {
  const tab = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  await tab.goto(page);
  await tab.evaluate(() => document.fonts.ready);
  await tab.screenshot({ path: file, type: "png" });
  await tab.close();
  console.log(`${width}×${height} → ${file}`);
}
await browser.close();
