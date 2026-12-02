# Scope brand and styling guide

The owner set this guide on 2026-12-02: Atlas's styling as the base, three stack accents, and every other colour taken from the illustration on the [AWS Amplify product page](https://aws.amazon.com/amplify/). It applies to the web app, the architecture diagrams, the README images, and anything else Scope shows. The Phase 2 web app takes its design tokens from here. When a colour or rule changes, change it here first.

## 1. Base: the owner's core style (from Atlas)

Scope follows the design language of the owner's [Atlas](https://github.com/saltylvn/atlas) build (`app/globals.css`):

- **Hairline borders instead of shadows.** Corner radius 12 px (Atlas), not the 2–4 px of AWS pages.
- **Dark is the signature theme.** Light follows the system setting, and the page can be pinned to either.
- **One brand accent** for focus, links, and primary buttons. Status is shown with quiet tinted badges, not loud fills.
- **Colours carry meaning.** Code uses the meaning names (section 3), never raw hues, so a meaning can change in one place.
- **Pastel accents are for fills, outlines, and badges.** Text in a pastel or bright accent uses a deeper "ink" shade of the same hue.
- **Type:** Inter for text, Manrope for display headings, Source Code Pro for numbers in tables and code. Fonts are bundled with the app, not loaded from a font service. (AWS pages use Amazon Ember, which is not licensed for other products, so Scope does not use it.)
- **Plain language** in every label (design §21, item 8).

## 1a. The feel: familiar to anyone who uses AWS, styled like Atlas

The owner wants Scope to feel familiar to anyone who uses AWS, while the skin stays the owner's Atlas style. In practice, familiarity comes from layout and behaviour; the look comes from Atlas.

**From AWS (familiar patterns):**

- **Console layout.** A dark top bar with the company switcher and user menu, a collapsible left navigation, breadcrumbs, and one main content area. A help panel can open on the right ("Info" links beside headings).
- **Patterns from Cloudscape**, AWS's open-source design system **(verify licence and current version in Phase 2)**: tables with sorting, filtering, a "showing 1–20 of N" pager, and column preferences; status shown as an icon plus a word ("Healthy", "At risk", "Waiting"), never colour alone; key–value summary panels; empty states that say what to do next; flash messages at the top of a page.
- **The warm near-black canvas and orange** of current AWS pages, and the bright pixel-glyph palette from the Amplify illustration (section 3).
- **A pixel-glyph motif of Scope's own** (small square blocks with simple marks, in the Amplify palette) for empty states, the public demo's landing page, and README images. It is drawn for Scope, never copied from AWS artwork.
- **Plain AWS-style labels** where they help ("Region", "Last synced", "Status"), next to Scope's plain-language rule.

**From Atlas (the skin):** hairline borders, no shadows, 12 px corners, Inter, Manrope, and Source Code Pro, quiet tinted badges, and colour by meaning (sections 1 and 4).

**Where the line sits.** Scope must never look like an AWS product or page. It uses no AWS, Amazon, or Amplify logos, no Amazon Ember font, and no copied AWS artwork, and it does not say "AWS" in its name or headings. "Built on AWS" appears only in the architecture page and README, as a plain statement. This keeps the familiarity honest and avoids implying AWS made or endorses Scope.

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

| Accent | On dark (`#13100B` canvas) | Ink for text on light | Ink ratio on `#F9F8F6` / `#F1EFEA` |
|---|---|---|---|
| Orange `#FF9900` | 8.9:1, usable as text | `#A35400` | 5.17 / 4.78 |
| Yellow `#FFF100` | 16.1:1, usable as text | `#6B6400` | 5.74 / 5.30 |
| React blue `#58C4DC` (dark) / `#149ECA` | 9.4:1 (`#58C4DC`) | `#07739A` | 5.04 / 4.65 |

- `#FF9900` on white is only 2.1:1, so orange text on a light background always uses `#A35400`.
- Text on an orange or yellow fill is the dark ink, never white.
- react.dev's own link blue `#087EA4` drops below 4.5:1 on Scope's light panels. That is why Scope's ink is `#07739A`.

## 3. Other colours: the AWS Amplify illustration palette

Every colour that is not one of the three accents comes from the pixel-glyph illustration on the [AWS Amplify product page](https://aws.amazon.com/amplify/): bright blocks on a warm near-black. Read 2026-12-02.

| Colour | Hex | Scope uses it for | Text on light uses |
|---|---|---|---|
| Near-black | `#13100B` | Dark canvas (also the page background) | |
| Pink | `#FF77A9` | Needs you: approvals waiting | `#B0306A` |
| Blue | `#5C95EE` | Information, and the first data series in charts | `#2F62C0` |
| Lilac | `#D27FE3` | AI and agents | `#8E3BA6` |
| Yellow | `#FFD940` | Caution: a client turning yellow, a deal going stale | `#7A5C00` |
| Dark olive | `#333A00` | Dark-mode fill behind backend badges (it is the dark partner of the yellow in the illustration) | |
| AWS orange | `#FF6200` | Not used: it would compete with the brand orange (see the note below) | |

**How exact these are.** The near-black and the orange match the page's own code (its background colour and the AWS logo). The other five were read from the owner's screenshot of the illustration, because this environment cannot download the image file. Check them against the image when the web app is built (Phase 2, task 2.1) and correct this table if they differ.

**Note on orange.** The current AWS logo on that page uses `#FF6200`. The owner chose "Amazon orange" for the brand, and this guide uses the classic `#FF9900`. If the owner prefers the current AWS orange, change `--brand-solid` and the dark `--brand` to `#FF6200` (6.3:1 on the dark canvas; text on it stays dark ink).

**Warm neutrals.** The page's other neutrals set the light theme: canvas `#F9F8F6` (its light buttons), text `#2F2C25` (its text on light). Surfaces in between (`#1C1914`, `#26221B` dark; `#FFFFFF`, `#F1EFEA` light) and the secondary text greys (`#5F5A4F`, `#7A7466`, `#C9C4B8`, `#9A9486`) are steps of the same warm tones.

**Kept from Atlas:** green for good and red for bad. The illustration has neither, and these two meanings need the colours people expect.

## 4. Colour meanings

| Meaning | Token | Colour | Notes |
|---|---|---|---|
| Brand, primary action, links | `--brand` | Amazon orange | One primary button per view |
| Backend, data pipeline, system | `--c-backend` | DuckDB yellow | Fills and outlines; text uses `--c-backend-ink` |
| Frontend, app | `--c-frontend` | React blue | |
| AI and agents | `--c-ai` | Amplify lilac | |
| Needs you (approvals waiting) | `--c-warn` | Amplify pink | |
| Information, tips | `--c-info` | Amplify blue | |
| Caution (health yellow, stale) | `--c-caution` | Amplify yellow | Warmer than the DuckDB yellow, so the two stay apart; always shown with a label |
| Good, on pace, healthy client | `--c-good` | green (Atlas) | |
| Bad, at risk, error | `--c-bad` | red (Atlas) | **Never orange**: orange is the brand, so it must not read as a warning |
| Data and neutral categories | `--c-data` | warm grey | |

Chart series take colours in this order: Amplify blue, lilac, pink, React blue, Amplify yellow, warm grey. The brand orange marks only "you are here" and the goal.

## 5. Design tokens

The Phase 2 app copies these values into its stylesheet, and a test checks every text pairing against 4.5:1. Contrast ratios below were measured on the canvas, surface, and second surface.

```css
:root {
  /* brand: Amazon orange */
  --brand: #a35400;              /* text, links, icons, focus on light: 5.2 / 5.5 / 4.8 */
  --brand-solid: #ff9900;        /* button fill */
  --brand-solid-hover: #e68a00;
  --on-brand: #2f2c25;           /* text on the fill */
  --brand-soft: color-mix(in oklab, #ff9900 12%, transparent);
  --brand-border: color-mix(in oklab, #ff9900 45%, transparent);

  /* backend: DuckDB Lemon Yellow */
  --c-backend: #fff100;
  --c-backend-ink: #6b6400;      /* 5.7 / 6.1 / 5.3 */
  --c-backend-soft: color-mix(in oklab, #fff100 18%, transparent);

  /* frontend: React blue */
  --c-frontend: #149eca;
  --c-frontend-ink: #07739a;     /* 5.0 / 5.4 / 4.7 */
  --c-frontend-soft: color-mix(in oklab, #149eca 12%, transparent);

  /* neutrals: AWS Amplify, warm */
  --canvas: #f9f8f6; --surface: #ffffff; --surface-2: #f1efea;
  --line: #e4e1da; --line-strong: #cfcac0;
  --ink: #2f2c25;                /* 13.1 */
  --ink-2: #5f5a4f;              /* 6.5 */
  --ink-3: #7a7466;              /* hints and disabled text only: 4.4 */

  /* Amplify illustration palette: fill, then ink for text on light (ratios on canvas / surface-2) */
  --c-warn: #ff77a9;    --c-warn-ink: #b0306a;     /* 5.7 / 5.3 */
  --c-info: #5c95ee;    --c-info-ink: #2f62c0;     /* 5.5 / 5.0 */
  --c-ai: #d27fe3;      --c-ai-ink: #8e3ba6;       /* 6.0 / 5.5 */
  --c-caution: #ffd940; --c-caution-ink: #7a5c00;  /* 5.9 / 5.4 */
  --c-olive: #333a00;

  /* kept from Atlas */
  --c-good: #30a46c; --c-bad: #e5484d;
  --c-data: #8a8478;

  --radius: 12px;
  --shadow: none;
}

@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --brand: #ff9900;            /* 8.9 / 8.2 / 7.4 */
    --brand-solid: #ff9900;
    --brand-solid-hover: #ffad33;
    --on-brand: #13100b;
    --c-backend-ink: #fff100;    /* 16.1 */
    --c-frontend: #58c4dc;
    --c-frontend-ink: #58c4dc;   /* 9.4 */
    --canvas: #13100b; --surface: #1c1914; --surface-2: #26221b;
    --line: #332e25; --line-strong: #47402f;
    --ink: #ffffff;              /* 19.0 */
    --ink-2: #c9c4b8;            /* 10.9 */
    --ink-3: #9a9486;            /* 6.3 */
    /* Amplify fills are bright enough to be text on dark: ratios on canvas / surface-2 */
    --c-warn-ink: #ff77a9;       /* 7.7 / 6.4 */
    --c-info-ink: #5c95ee;       /* 6.3 / 5.3 */
    --c-ai-ink: #d27fe3;         /* 7.1 / 5.9 */
    --c-caution-ink: #ffd940;    /* 13.8 / 11.5 */
    --c-backend-soft: #333a00;   /* olive fill behind backend badges */
    --c-good: #3ecf8e; --c-bad: #ec5d5e;
    --c-data: #7a7466;
  }
}
```

## 6. Charts

- Series colours come from the meaning tokens, never from the brand orange. A chart's own highlight (the "you are here" point, the goal line) may use the brand.
- Goal and pace: actual in `--c-good` when on pace and `--c-bad` when behind; the goal line in `--ink-3`, dashed.
- Every chart has a table view, and every number links to its records (design §21, item 5).

## 7. Diagrams

Architecture diagrams (README, `docs/architecture/`) colour nodes by layer: backend nodes outlined in the DuckDB yellow, frontend nodes in React blue, AWS edges and Scope's own boxes in orange, and agents in Amplify lilac. The same colours appear in the app's Architecture page (build plan 2.7).

## 8. Logos and names

The colours only signal the stack. Scope does not use the Amazon, AWS, DuckDB, or React logos except where their published guidelines allow (for example, a "built with" list). Scope is not affiliated with any of them.
