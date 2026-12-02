import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

/**
 * Every text colour in styles.css against the surfaces it sits on, in both themes, must pass
 * WCAG AA (4.5:1 for body text). Colours are read from the stylesheet, so a token change that
 * breaks contrast fails here.
 */
const css = readFileSync(resolve(__dirname, "../styles.css"), "utf8");

function block(selector: string): Record<string, string> {
  const start = css.indexOf(selector);
  const body = css.slice(css.indexOf("{", start) + 1, css.indexOf("}", start));
  const out: Record<string, string> = {};
  for (const m of body.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})/g)) out[m[1]!] = m[2]!;
  return out;
}

const light = block(":root {");
const dark = { ...light, ...block(':root[data-theme="dark"]') };

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi! + 0.05) / (lo! + 0.05);
}

const TEXT = ["ink", "ink-2", "ink-3", "brand", "c-backend-ink", "c-frontend-ink", "c-warn-ink", "c-info-ink", "c-ai-ink", "c-caution-ink", "c-good-ink", "c-bad-ink"];
const SURFACES = ["canvas", "surface", "surface-2"];

describe.each([
  ["light", light],
  ["dark", dark],
])("%s theme", (_, theme) => {
  it.each(TEXT)("--%s passes AA on every surface", (token) => {
    for (const surface of SURFACES) {
      const ratio = contrast(theme[token]!, theme[surface]!);
      expect(ratio, `${token} on ${surface}`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("text on the brand fill passes AA", () => {
    expect(contrast(theme["on-brand"]!, theme["brand-solid"]!)).toBeGreaterThanOrEqual(4.5);
  });
});

it("the dark theme block and the system-dark block agree", () => {
  const start = css.indexOf(":root[data-theme=\"system\"]");
  const system = css.slice(css.indexOf("{", start) + 1, css.indexOf("}", start));
  for (const m of system.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})/g)) {
    expect(dark[m[1]!], m[1]).toBe(m[2]);
  }
});
