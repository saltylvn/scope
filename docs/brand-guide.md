# Scope brand and styling guide

The owner set this guide on 2026-12-02. It applies to the web app, the architecture diagrams, the README images, and anything else Scope shows. The Phase 2 web app takes its design tokens from here. When a colour or rule changes, change it here first.

## 1. Base: the owner's core style (from Atlas)

Scope follows the design language of the owner's [Atlas](https://github.com/saltylvn/atlas) build (`app/globals.css`):

- **Neutral greys with no tint.** Hairline borders instead of shadows. Corner radius 12 px.
- **Dark is the signature theme.** Light follows the system setting, and the page can be pinned to either.
- **One brand accent** for focus, links, and primary buttons. Status is shown with quiet tinted badges, not loud fills.
- **Colours carry meaning.** Code uses the meaning names (section 3), never raw hues, so a meaning can change in one place.
- **Pastel accents are for fills, outlines, and badges.** Text in a pastel or bright accent uses a deeper "ink" shade of the same hue.
- **Type:** Inter for text, Manrope for display headings, Source Code Pro for numbers in tables and code. Fonts are bundled with the app, not loaded from a font service.
- **Plain language** in every label (design §21, item 8).

## 2. The three accents

Each accent stands for one part of the stack.

| Role | Colour | Hex | Source | Used for |
|---|---|---|---|---|
| **Main accent** (brand) | Amazon orange | `#FF9900` | Amazon / AWS brand orange | Scope's identity, primary buttons, focus rings, links, the active navigation item |
| **Backend accent** | DuckDB Lemon Yellow | `#FFF100` | [DuckDB design manual](https://duckdb.org/design/manual/) | The pipeline, the lake, DuckDB, Lambda and Step Functions, data freshness, backend nodes in diagrams |
| **Frontend accent** | React blue | `#149ECA` (brand), `#58C4DC` (dark), `#087EA4` (link) | [react.dev colours](https://github.com/reactjs/react.dev/blob/main/colors.js) | The web app, `DataSource`, the browser, DuckDB-Wasm, frontend nodes in diagrams |

The hex values were checked against those sources on 2026-12-02.

### Contrast (WCAG AA: 4.5:1 for text)

All three accents are bright. On a light background none of them is dark enough for text, so each has a deeper ink shade. All ratios were measured.

| Accent | On dark (`#141414` canvas) | Ink for text on light | Ink ratio on `#FCFCFC` / `#F4F4F4` |
|---|---|---|---|
| Orange `#FF9900` | 8.6:1, usable as text | `#A35400` | 5.35 / 4.99 |
| Yellow `#FFF100` | 15.7:1, usable as text | `#6B6400` | 5.94 / 5.54 |
| React blue `#58C4DC` (dark) / `#149ECA` | 9.1:1 (`#58C4DC`) | `#07739A` | 5.21 / 4.86 |

- `#FF9900` on white is only 2.1:1, so orange text on a light background always uses `#A35400`.
- Text on an orange or yellow fill is ink (`#171717`): 8.4:1 on orange and 15.2:1 on yellow. It is never white.
- react.dev's own link blue `#087EA4` is 4.52:1 on the canvas but drops below 4.5:1 on `#F4F4F4`. That is why Scope's ink is `#07739A`.

## 3. Colour meanings

| Meaning | Token | Hue | Notes |
|---|---|---|---|
| Brand, primary action | `--brand` | orange | One primary button per view |
| Backend, data pipeline, system | `--c-backend` | yellow | Pastel use: fills and outlines; text uses `--c-backend-ink` |
| Frontend, app | `--c-frontend` | React blue | |
| AI and agents | `--c-ai` | purple | From Atlas |
| Needs you (approvals waiting) | `--c-warn` | teal | From Atlas |
| Good, on pace, healthy client | `--c-good` | green | From Atlas |
| Bad, at risk, error | `--c-bad` | red | From Atlas. **Never orange**: orange is the brand, so it must not read as a warning |
| Data and neutral categories | `--c-data` | grey | |

Client health uses green, yellow (`--c-caution`, a softer amber `#F2B33D`, not the DuckDB yellow), and red. The DuckDB yellow is kept for the backend so the two meanings do not mix.

## 4. Design tokens

The Phase 2 app copies these values into its stylesheet, and a test checks every text pairing against 4.5:1.

```css
:root {
  /* brand: Amazon orange */
  --brand: #a35400;              /* text, icons, focus on light */
  --brand-solid: #ff9900;        /* button fill */
  --brand-solid-hover: #e68a00;
  --on-brand: #171717;           /* text on the fill */
  --brand-soft: color-mix(in oklab, #ff9900 12%, transparent);
  --brand-border: color-mix(in oklab, #ff9900 45%, transparent);

  /* backend: DuckDB Lemon Yellow */
  --c-backend: #fff100;
  --c-backend-ink: #6b6400;
  --c-backend-soft: color-mix(in oklab, #fff100 18%, transparent);

  /* frontend: React blue */
  --c-frontend: #149eca;
  --c-frontend-ink: #07739a;
  --c-frontend-soft: color-mix(in oklab, #149eca 12%, transparent);

  /* neutrals (Atlas) */
  --canvas: #fcfcfc; --surface: #ffffff; --surface-2: #f4f4f4;
  --line: #e6e6e6; --line-strong: #d4d4d4;
  --ink: #171717; --ink-2: #525252; --ink-3: #7a7a7a;

  /* meanings (Atlas) */
  --c-good: #30a46c; --c-bad: #e5484d; --c-warn: #7ccfc2; --c-warn-ink: #0b6b60;
  --c-ai: #8e4ec6; --c-data: #8d8d8d; --c-caution: #f2b33d;

  --radius: 12px;
  --shadow: none;
}

@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --brand: #ff9900;
    --brand-solid: #ff9900;
    --brand-solid-hover: #ffad33;
    --c-backend-ink: #fff100;
    --c-frontend: #58c4dc;
    --c-frontend-ink: #58c4dc;
    --canvas: #141414; --surface: #1a1a1a; --surface-2: #232323;
    --line: #2a2a2a; --line-strong: #3a3a3a;
    --ink: #ededed; --ink-2: #a1a1a1; --ink-3: #7c7c7c;
    --c-good: #3ecf8e; --c-bad: #ec5d5e; --c-warn: #8fdccf; --c-warn-ink: #8fdccf;
    --c-ai: #9a5cd0; --c-data: #6f6f6f;
  }
}
```

## 5. Charts

- Series colours come from the meaning tokens, never from the brand orange. A chart's own highlight (the "you are here" point, the goal line) may use the brand.
- Goal and pace: actual in `--c-good` when on pace and `--c-bad` when behind; the goal line in `--ink-3`, dashed.
- Every chart has a table view, and every number links to its records (design §21, item 5).

## 6. Diagrams

Architecture diagrams (README, `docs/architecture/`) colour nodes by layer: backend nodes outlined in the DuckDB yellow, frontend nodes in React blue, AWS edges and Scope's own boxes in orange, and agents in purple. The same colours appear in the app's Architecture page (build plan 2.7).

## 7. Logos and names

The colours only signal the stack. Scope does not use the Amazon, AWS, DuckDB, or React logos except where their published guidelines allow (for example, a "built with" list). Scope is not affiliated with any of them.
