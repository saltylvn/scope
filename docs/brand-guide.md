# Scope brand and styling guide

The owner set this guide on 2026-12-02: Atlas's styling as the base, three stack accents, and every other colour taken from the illustration on the [AWS Amplify product page](https://aws.amazon.com/amplify/). It applies to the web app, the architecture diagrams, the README images, and anything else Scope shows. The Phase 2 web app takes its design tokens from here. When a colour or rule changes, change it here first.

## 1. Base: the owner's core style (from Atlas)

Scope follows the design language of the owner's [Atlas](https://github.com/saltylvn/atlas) build (`app/globals.css`):

- **Hairline borders instead of shadows.** Corner radius 12 px (Atlas), not the 2–4 px of AWS pages.
- **Scope follows the device's light or dark setting** (owner, 2026-12-02). Light and dark are both first-class and both tested; the owner mostly uses light. The theme switch cycles System → Light → Dark and remembers a pinned choice. Atlas's dark-first default does not carry over to Scope. The top bar stays dark in both themes, like the AWS console.
- **One brand accent** for focus, links, and primary buttons. Status is shown with quiet tinted badges, not loud fills.
- **Colours carry meaning.** Code uses the meaning names (section 4), never raw hues, so a meaning can change in one place.
- **Pastel accents are for fills, outlines, and badges.** Text in a pastel or bright accent uses a deeper "ink" shade of the same hue.
- **Type:** Inter for text, Manrope for display headings, Source Code Pro for numbers in tables and code. Fonts are bundled with the app, not loaded from a font service. (AWS pages use Amazon Ember, which is not licensed for other products, so Scope does not use it.)
- **Plain language** in every label (design §21, item 8).

## 1a. The feel: familiar to anyone who uses AWS, styled like Atlas

The owner wants Scope to feel familiar to anyone who uses AWS, while the skin stays the owner's Atlas style. In practice, familiarity comes from layout and behaviour; the look comes from Atlas.

**From AWS (familiar patterns):**

- **Console layout.** A dark top bar with the company switcher and user menu, a collapsible left navigation, breadcrumbs, and one main content area. A help panel can open on the right ("Info" links beside headings).
- **Patterns from Cloudscape**, AWS's open-source design system **(verify licence and current version in Phase 2)**: tables with sorting, filtering, a "showing 1–20 of N" pager, and column preferences; status shown as an icon plus a word ("Healthy", "At risk", "Waiting"), never colour alone; key–value summary panels; empty states that say what to do next; flash messages at the top of a page.
- **The warm near-black canvas and orange** of current AWS pages, and the pixel-glyph blocks of the Amplify illustration, now limited to the four logo colours (section 2).
- **A pixel-glyph motif of Scope's own** (small square blocks with simple marks, in the four logo colours) for empty states, the public demo's landing page, and README images. It is drawn for Scope, never copied from AWS artwork.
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

## 2. The four logo colours (owner, 2026-12-03)

Scope uses only the four colours in its logo. Everything else is a slate neutral (section 1c): canvas, surfaces, lines, text and the grey `--c-data`. No other hue appears in the app, the social card or diagrams.

| Colour | Hex | Ink for text on light | Was | Used for |
|---|---|---|---|---|
| **Orange** (brand) | `#FF9900` | `#A35400` | Amazon orange | Scope's identity, primary buttons, focus rings, the active navigation item, the goal, and "needs you" (approvals and leads waiting) |
| **Blue** | `#5C95EE` | `#2F62C0` | Amplify blue | Links, the frontend, information, the first chart series, and good / healthy / on pace |
| **Lilac** | `#D27FE3` | `#8E3BA6` | Amplify lilac | AI and agents, and bad / at risk / behind pace |
| **Yellow** | `#FFF100` | `#6B6400` | DuckDB yellow | The backend and pipeline, and caution / watch / stale |

On dark backgrounds the four colours themselves are the text colours. Text on an orange or yellow fill is the dark ink, never white. `apps/web/src/lib/contrast.test.ts` checks every pairing on every build.

**Removed** on the owner's request: React blue (`#149ECA`, the frontend now uses the logo blue), Amplify pink (`#FF77A9`), the warmer Amplify yellow (`#FFD940`, the logo's yellow is now `#FFF100` everywhere, including the top-bar logo), dark olive (`#333A00`), and Atlas's green and red for good and bad.

**Why lilac, not orange, for "at risk".** Orange is the brand and the "your move" colour; if it also meant "bad", the brand would read as a warning. Lilac also marks AI, so status is never colour alone: every status carries an icon and a word (● healthy, ■ watch, ▲ at risk, ◆ needs you).

## 3. Where the colours came from

The orange is Amazon's classic brand orange. The blue and lilac come from the pixel-glyph illustration on the [AWS Amplify product page](https://aws.amazon.com/amplify/) (read 2026-12-02 from the owner's screenshot), and the yellow from the [DuckDB design manual](https://duckdb.org/design/manual/). Together they make the four blocks of the Scope logo.

## 4. Colour meanings

| Meaning | Token | Colour | Notes |
|---|---|---|---|
| Brand, primary action | `--brand` | Orange | One primary button per view |
| Needs you (approvals, leads waiting) | `--c-warn` | Orange | With ◆ and a word |
| Backend, data pipeline, system | `--c-backend` | Yellow | Text uses `--c-backend-ink` |
| Caution (watch, stale) | `--c-caution` | Yellow | With ■ and a word |
| Frontend, app, links | `--c-frontend` | Blue | |
| Information, tips | `--c-info` | Blue | |
| Good, on pace, healthy client | `--c-good` | Blue | With ● and a word |
| AI and agents | `--c-ai` | Lilac | |
| Bad, at risk, behind pace, error | `--c-bad` | Lilac | With ▲ and a word; **never orange** |
| Data and neutral categories | `--c-data` | slate grey | A neutral, not a colour |

Chart series take colours in this order: blue, lilac, yellow, then slate grey. A chart that needs more than four series folds the rest into "Other". The orange marks only "you are here" and the goal.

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
| `--brand` / `--brand-solid` | `#A35400` / `#FF9900` | `#FF9900` | Orange: brand text and focus / fills |
| `--c-backend(-ink)`, `--c-caution(-ink)` | `#FFF100` / `#6B6400` | `#FFF100` | Yellow |
| `--c-frontend(-ink)`, `--c-info(-ink)`, `--c-good(-ink)` | `#5C95EE` / `#2F62C0` | `#5C95EE` | Blue |
| `--c-ai(-ink)`, `--c-bad(-ink)` | `#D27FE3` / `#8E3BA6` | `#D27FE3` | Lilac |
| `--c-warn(-ink)` | `#FF9900` / `#A35400` | `#FF9900` | Orange: needs you |
| `--radius` | 12 px cards, 6–8 px controls | | Atlas |

## 6. Charts

- Series colours come from the meaning tokens, never from the brand orange. A chart's own highlight (the "you are here" point, the goal line) may use the brand.
- Goal and pace: actual in `--c-good` when on pace and `--c-bad` when behind; the forecast a soft tint of the same hue; the goal line in `--ink-3`, dashed.
- Every chart has a table view, and every number links to its records (design §21, item 5).

## 7. Diagrams

Architecture diagrams (README, `docs/architecture/`) colour nodes by layer: backend nodes outlined in the DuckDB yellow, frontend nodes in the logo blue, AWS edges and Scope's own boxes in orange, and agents in lilac (section 2). The same colours appear in the app's Architecture page (build plan 2.7).

## 8. Logos and names

The colours only signal the stack. Scope does not use the Amazon, AWS, DuckDB, or React logos except where their published guidelines allow (for example, a "built with" list). Scope is not affiliated with any of them.

## 9. Social preview card

`apps/web/scripts/social/preview.html`, rendered by `pnpm social` (in `apps/web`) to `apps/web/public/og.png` (1200 × 630, the link preview for the demo) and `docs/images/social-preview.png` (1280 × 640, for the GitHub repository's social preview, uploaded by hand in Settings → General). Light theme, slate neutrals and the faint grid (section 1c), with three equal cards: pipeline pace, speed to lead and client health (owner, 2026-12-03). Status in the client card is an icon plus a word, in the health colours (§4). It shows demo numbers from Lumen & Lark, so re-render when the seed changes. The Open Graph and X tags are added to the demo build only (`vite.config.ts`, `socialTags`); a client deployment is private and gets none.
