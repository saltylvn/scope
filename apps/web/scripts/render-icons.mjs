// Render Scope's app icons from the logo (public/favicon.svg) with Playwright.
// The PNGs are full-bleed squares (phones round the corners themselves). Run: `pnpm icons`.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { chromium } from "@playwright/test";

const pub = resolve(import.meta.dirname, "../public");
const svg = readFileSync(resolve(pub, "favicon.svg"), "utf8").replace('rx="7" fill="#171717"', 'fill="#171717"');
const outputs = [
  ["icon-192.png", 192],
  ["icon-512.png", 512],
  ["apple-touch-icon.png", 180],
];

const browser = await chromium.launch();
for (const [name, size] of outputs) {
  const tab = await browser.newPage({ viewport: { width: size, height: size }, deviceScaleFactor: 1 });
  await tab.setContent(`<style>html,body{margin:0}svg{display:block;width:${size}px;height:${size}px}</style>${svg}`);
  await tab.screenshot({ path: resolve(pub, name), type: "png" });
  await tab.close();
}
await browser.close();
