# Scope brand and styling guide

The owner set this guide on 2026-12-02: Atlas's styling as the base, three stack accents, and every other colour taken from the illustration on the [AWS Amplify product page](https://aws.amazon.com/amplify/). It applies to the web app, the architecture diagrams, the README images, and anything else Scope shows. The Phase 2 web app takes its design tokens from here. When a colour or rule changes, change it here first.

## 1. Base: the owner's core style (from Atlas)

Scope follows the design language of the owner's [Atlas](https://github.com/saltylvn/atlas) build (`app/globals.css`):

- **Hairline borders instead of shadows.** Corner radius 12 px (Atlas), not the 2–4 px of AWS pages.
- **Scope follows the device's light or dark setting** (owner, 2026-12-02). Light and dark are both first-class and both tested; the owner mostly uses light. The theme switch cycles System → Light → Dark and remembers a pinned choice. Atlas's dark-first default does not carry over to Scope. The top bar stays dark in both themes, like the AWS console.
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

**Where the line sits.** Scope must never look like an AWS product or page. It uses no AWS, Amazon, or Amplify logos, no Amazon Ember font, and no copied AWS artwork, and it does not say "AWS" in its name or headings. "Built on AWS" appears only in the architecture page, the README and the social preview card (owner, 2026-12-03), as a plain statement in text with the services named. This keeps the familiarity honest and avoids implying AWS made or endorses Scope.

## 1b. Removed: nitro-ui.com influence (owner, 2026-12-03)

On 2026-12-02 the owner took styling from nitro-ui.com as an influence (warm paper and brown ink, an orange tick-mark section divider, diagonal hatching, 7 px control corners). On 2026-12-03 the owner removed it, because it clashed with the Atlas and AWS styling. The neutrals then moved to cool slate (section 1c), section headings are plain mono caps labels as in Atlas, and the uncertain part of a chart is a soft tint of the same hue. The small mono caps labels stay: they are Atlas's own ("eyebrow").

## 1c. Influence: runkiri.com (owner, 2026-12-03)

The owner asked for "a lot" of styling from [runkiri.com](https://runkiri.com), with the AWS Amplify colours as the accents and Atlas's fonts and foundations kept. The owner picked the draft that keeps Atlas's shape. Taken:

- **Cool slate neutrals** in both themes (section 5): dark canvas `#0F1419`, light canvas `#F5F7FA`. The Amplify page uses a close slate (`#161D26`) too.
- **A faint grid** behind the page content (`.grid-bg`).
- **Panel headers** as a strip with a mono title (`Card`).
- **Boxed mono tags** for small states such as "Demo" and "Phase 5" (`.tag`).
- **Joined metric tiles**: one panel with hairline dividers instead of separate cards.
- **The active nav item** marked with a bar in the brand orange on its left.
- **A pixel block beside a card's label**, in the Amplify colour for the card's meaning (section 4). It is decoration: the status badge still carries the icon and the word.

Not taken: its yellow accent (Scope's brand stays Amazon orange and the accents stay Amplify's), its fonts (Instrument Sans, JetBrains Mono), its sharp corners and offset panel frame (Atlas's 12 px corners stay), its logo and illustrations.

## 2. The three accents

Each accent stands for one part of the stack.

| Role | Colour | Hex | Source | Used for |
|---|---|---|---|---|
| **Main accent** (brand) | Amazon orange | `#FF9900` | Amazon / AWS brand orange | Scope's identity, primary buttons, focus rings, links, the active navigation item |
| **Backend accent** | DuckDB Lemon Yellow | `#FFF100` | [DuckDB design manual](https://duckdb.org/design/manual/) | The pipeline, the lake, DuckDB, Lambda and Step Functions, data freshness, backend nodes in diagrams |
| **Frontend accent** | React blue | `#149ECA` (brand), `#58C4DC` (dark), `#087EA4` (link) | [react.dev colours](https://github.com/reactjs/react.dev/blob/main/colors.js) | The web app, `DataSource`, the browser, DuckDB-Wasm, frontend nodes in diagrams |

The hex values were checked against those sources on 2026-12-02.

### Contrast (WCAG AA: 4.5:1 for text)

The ratios below were measured on the first neutrals. The current neutrals (section 5) are checked by a test on every build, so the stylesheet, not this table, is the record.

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
| Near-black | `#13100B` | The illustration's background; Scope's dark canvas is the warmer `#1A120E` (section 1b) | |
| Pink | `#FF77A9` | Needs you: approvals waiting | `#B0306A` |
| Blue | `#5C95EE` | Information, and the first data series in charts | `#2F62C0` |
| Lilac | `#D27FE3` | AI and agents | `#8E3BA6` |
| Yellow | `#FFD940` | Caution: a client turning yellow, a deal going stale | `#7A5C00` |
| Dark olive | `#333A00` | Dark-mode fill behind backend badges (it is the dark partner of the yellow in the illustration) | |
| AWS orange | `#FF6200` | Not used: it would compete with the brand orange (see the note below) | |

**How exact these are.** The near-black and the orange match the page's own code (its background colour and the AWS logo). The other five were read from the owner's screenshot of the illustration, because this environment cannot download the image file. Check them against the image when the web app is built (Phase 2, task 2.1) and correct this table if they differ.

**Note on orange.** The current AWS logo on that page uses `#FF6200`. The owner chose "Amazon orange" for the brand, and this guide uses the classic `#FF9900`. If the owner prefers the current AWS orange, change `--brand-solid` and the dark `--brand` to `#FF6200` (6.3:1 on the dark canvas; text on it stays dark ink).

**Neutrals.** The app's neutrals are the cool slate of section 1c (owner, 2026-12-03); the Amplify page's warm near-black and off-white are no longer used for backgrounds.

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

The single source of the values is [`apps/web/src/styles.css`](../apps/web/src/styles.css). `apps/web/src/lib/contrast.test.ts` reads that file and fails the build if any text colour falls below 4.5:1 on the canvas, surface, or second surface, in either theme, or if text on the orange fill does. So this guide names the tokens and their jobs; the stylesheet holds the numbers.

| Token | Light | Dark | Job |
|---|---|---|---|
| `--canvas` | `#F5F7FA` | `#0F1419` | Page background (cool slate, section 1c) |
| `--surface` | `#FFFFFF` | `#171D24` | Cards and panels |
| `--surface-2` | `#EDF0F5` | `#1E252D` | Table headers, tracks, code |
| `--line`, `--line-strong` | `#DDE3EB`, `#C5CED9` | `#2A313A`, `#34404C` | Hairlines |
| `--ink`, `--ink-2`, `--ink-3` | `#0F1419`, `#454E59`, `#5E6773` | `#F2F0EB`, `#C9CDD2`, `#98A1AC` | Text, secondary text, hints |
| `--topbar` | `#0F1419` | `#0F1419` | The console-style top bar, dark in both themes |
| `--brand` / `--brand-solid` | `#A35400` / `#FF9900` | `#FF9900` | Amazon orange: links and focus / fills |
| `--c-backend(-ink)` | `#FFF100` / `#6B6400` | `#FFF100` | DuckDB yellow |
| `--c-frontend(-ink)` | `#149ECA` / `#07739A` | `#58C4DC` | React blue |
| `--c-warn`, `--c-info`, `--c-ai`, `--c-caution` | Amplify fills with deeper inks | Amplify fills | Meanings in section 4 |
| `--c-good`, `--c-bad` | `#30A46C`, `#E5484D` | `#3ECF8E`, `#EC5D5E` | Kept from Atlas |
| `--radius` | 12 px cards, 6–8 px controls | | Atlas |

## 6. Charts

- Series colours come from the meaning tokens, never from the brand orange. A chart's own highlight (the "you are here" point, the goal line) may use the brand.
- Goal and pace: actual in `--c-good` when on pace and `--c-bad` when behind; the forecast a soft tint of the same hue; the goal line in `--ink-3`, dashed.
- Every chart has a table view, and every number links to its records (design §21, item 5).

## 7. Diagrams

Architecture diagrams (README, `docs/architecture/`) colour nodes by layer: backend nodes outlined in the DuckDB yellow, frontend nodes in React blue, AWS edges and Scope's own boxes in orange, and agents in Amplify lilac. The same colours appear in the app's Architecture page (build plan 2.7).

## 8. Logos and names

The colours only signal the stack. Scope does not use the Amazon, AWS, DuckDB, or React logos except where their published guidelines allow (for example, a "built with" list). Scope is not affiliated with any of them.

## 9. Social preview card

`apps/web/scripts/social/preview.html`, rendered by `pnpm social` (in `apps/web`) to `apps/web/public/og.png` (1200 × 630, the link preview for the demo) and `docs/images/social-preview.png` (1280 × 640, for the GitHub repository's social preview, uploaded by hand in Settings → General). Light theme, slate neutrals and the faint grid (section 1c), with three equal cards: pipeline pace, speed to lead and client health (owner, 2026-12-03). Status in the client card is an icon plus a word, in the health colours (§4). It shows demo numbers from Lumen & Lark, so re-render when the seed changes. The Open Graph and X tags are added to the demo build only (`vite.config.ts`, `socialTags`); a client deployment is private and gets none.
