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

- ~~Cool slate neutrals~~ and ~~a faint grid~~: both removed later the same day (owner: no graph-paper look, nothing blueish). The neutrals are now Atlas's greys (section 5).
- **Panel headers** as a strip with a mono title (`Card`).
- **Boxed mono tags** for small states such as "Demo" and "Phase 5" (`.tag`).
- **Joined metric tiles**: one panel with hairline dividers instead of separate cards.
- **The active nav item** marked with a bar in the brand orange on its left.
- **A pixel block beside a card's label**, in the colour for the card's meaning (section 4). It is decoration: the status badge still carries the icon and the word.
- **"Works with what you already use"**: a slowly moving row of the systems Scope connects to (`WorksWith`, on Overview and Architecture). Names only; the line under it says what works today and what is on the build plan. It pauses on hover and focus and stands still for reduced motion.

Not taken: its yellow accent (Scope's brand stays Amazon orange and the accents stay Amplify's), its fonts (Instrument Sans, JetBrains Mono), its sharp corners and offset panel frame (Atlas's 12 px corners stay), its logo and illustrations.

## 1d. Influence: duckdb.org (owner, 2026-12-03)

The owner added [duckdb.org](https://duckdb.org) as a styling influence, read on 2026-12-03. It suits Scope: a near-white page (`#FCFCFC`, the same as Atlas's), black text, hairline cards, and yellow `#FFF100` as the one loud colour. Taken so far, as small changes:

- **Pill buttons.** Buttons and small controls are fully rounded (Save, the pager, chart toggles, the "Works with" items). Cards keep Atlas's 12 px corners.
- **A soft yellow notice strip.** The demo notice fades from a yellow tint to the surface, like DuckDB's announcement bar.
- **Text on a bright fill is dark.** The primary button's label is the dark ink (it was white, which failed contrast on orange).

Worth taking later: bento-style feature cards with a bold title and a small line icon, grey outline illustrations, and one centred headline on a landing page. Not taken: its typeface (Suisse Intl; Scope keeps Atlas's fonts), its duck logo and artwork, and yellow as the main colour (orange and blue stay first, section 2).

## 2. The four logo colours (owner, 2026-12-03)

Scope uses only the four colours in its logo, in this order of how often they appear. Everything else is one of Atlas's neutral greys (section 5): canvas, surfaces, lines, text and the grey `--c-data`. No other hue appears in the app, the social card or diagrams.

| Rank | Colour | Hex | Used for |
|---|---|---|---|
| 1 (main) | **Orange** | `#FF9900` | Scope's identity, primary buttons, focus rings, the active navigation item, the goal, "needs you", and at risk / behind pace |
| 1 (main) | **Blue** | `#5C95EE` | Links, the frontend, information, the first chart series, and healthy / on pace |
| 2 | **Yellow** | `#FFF100` (edge `#EDDD0C`) | The backend and pipeline, and watch / stale; the demo notice strip and the logo's fourth square |
| 3 (least) | **Purple** | `#D27FE3` | The logo, and AI agents only (from Phase 5). Never a status. |

**Text stays neutral.** Words are the ink colours (black on light, off-white on dark); the colour sits in the shape beside the word (● healthy, ■ watch, ▲ at risk, ◆ needs you), so status is never colour alone and no brown or olive "ink shades" are needed. The one exception is links, in a deeper blue (`#2F62C0` on light, `#5C95EE` on dark) so they pass WCAG AA. Text on an orange or yellow fill is the dark ink. `apps/web/src/lib/contrast.test.ts` checks every pairing on every build.

**Removed** on the owner's request: React blue (`#149ECA`), the brown orange ink (`#A35400`), the olive yellow ink (`#6B6400`), lilac as a status colour, Amplify pink (`#FF77A9`), the warmer yellow (`#FFD940`), dark olive (`#333A00`), and Atlas's green and red.

## 3. Where the colours came from

The orange is Amazon's classic brand orange. The blue and purple come from the pixel-glyph illustration on the [AWS Amplify product page](https://aws.amazon.com/amplify/) (read 2026-12-02 from the owner's screenshot), and the yellow from the [DuckDB design manual](https://duckdb.org/design/manual/). Together they make the four blocks of the Scope logo.

## 4. Colour meanings

| Meaning | Token | Colour | Notes |
|---|---|---|---|
| Brand, primary action | `--brand-solid` | Orange | One primary button per view |
| Needs you (approvals, leads waiting) | `--c-warn` | Orange | ◆ and a word |
| Bad, at risk, behind pace | `--c-bad` | Orange | ▲ and a word |
| Frontend, app, links | `--c-frontend` | Blue | Link text `--c-frontend-ink` |
| Information, tips | `--c-info` | Blue | |
| Good, on pace, healthy client | `--c-good` | Blue | ● and a word |
| Backend, data pipeline, system | `--c-backend` | Yellow | |
| Caution (watch, stale) | `--c-caution` | Yellow | ■ and a word |
| AI and agents | `--c-ai` | Purple | The least-used colour |
| Data and neutral categories | `--c-data` | grey | A neutral, not a colour |

Every `-ink` token other than the link blue is the neutral ink. Chart series take colours in this order: blue, orange, yellow, then grey; purple only for an AI series. A chart that needs more than four series folds the rest into "Other".

## 5. Design tokens

The single source of the values is [`apps/web/src/styles.css`](../apps/web/src/styles.css). `apps/web/src/lib/contrast.test.ts` reads that file and fails the build if any text colour falls below 4.5:1 on the canvas, surface, or second surface, in either theme, or if text on the orange fill does. So this guide names the tokens and their jobs; the stylesheet holds the numbers.

| Token | Light | Dark | Job |
|---|---|---|---|
| `--canvas` | `#FCFCFC` | `#141414` | Page background (Atlas's greys; no grid) |
| `--surface` | `#FFFFFF` | `#1A1A1A` | Cards and panels |
| `--surface-2` | `#F4F4F4` | `#232323` | Table headers, tracks, code |
| `--line`, `--line-strong` | `#E6E6E6`, `#D4D4D4` | `#2A2A2A`, `#3A3A3A` | Hairlines |
| `--ink`, `--ink-2`, `--ink-3` | `#171717`, `#525252`, `#6B6B6B` | `#EDEDED`, `#A1A1A1`, `#8C8C8C` | Text, secondary text, hints. Atlas's values, except `--ink-3`, darkened from Atlas's `#7A7A7A` / `#7C7C7C` to pass WCAG AA on the second surface |
| `--topbar` | `#171717` | `#171717` | The console-style top bar, dark in both themes |
| `--brand` / `--brand-solid` | `#0F1419` / `#FF9900` | `#F2F0EB` / `#FF9900` | Active-item text (neutral) / orange fills, focus |
| `--c-warn`, `--c-bad` | `#FF9900` | `#FF9900` | Orange: needs you, at risk |
| `--c-frontend`, `--c-info`, `--c-good` | `#5C95EE` | `#5C95EE` | Blue; link text `--c-frontend-ink` / `--c-info-ink` is `#2F62C0` on light |
| `--c-backend`, `--c-caution` | `#FFF100` | `#FFF100` | Yellow |
| `--c-ai` | `#D27FE3` | `#D27FE3` | Purple, least used |
| other `-ink` tokens | `#0F1419` | `#F2F0EB` | Neutral text beside a coloured shape |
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

`apps/web/scripts/social/preview.html`, rendered by `pnpm social` (in `apps/web`) to `apps/web/public/og.png` (1200 × 630, the link preview for the demo) and `docs/images/social-preview.png` (1280 × 640, for the GitHub repository's social preview, uploaded by hand in Settings → General). "In focus" (owner, 2026-12-03; chosen from three concepts, replaced for a few hours by "Bento", then brought back by the owner with the newer insights and the duckdb.org styling): a scope lens over greyed-out CRM rows, with pipeline pace, speed to lead and client health sharp inside it. The left side is plain text in the manner of Atlas's card: three plain statements with a colour bar each, one short paragraph, an "Also" row of pills for the other Phase 4 insights (forecast gap, weekly review, AI readiness), a "Built with" block listing the stack by layer (App, Data, AWS, AI; the AI line is marked "next" as it is on the plan), and a bottom line of three plain facts (open source, mobile-first, human-approved AI) beside `github.com/saltylvn/scope` in a pill. The owner asked for the stack and other factors on the card, not the test count or the budget. The "Live demo" pill is the bright yellow with its `#EDDD0C` edge. Light theme in Atlas's greys and fonts, the four logo colours only. The lens shows demo numbers from Lumen & Lark, so re-render when the seed changes. Drop "(next)" from the AI line when Phase 5 ships. The Open Graph and X tags are added to the demo build only (`vite.config.ts`, `socialTags`); a client deployment is private and gets none.
