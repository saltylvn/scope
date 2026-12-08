# Architecture diagram

The picture at the top of the README's "How it is built": `docs/images/architecture-light.svg` and `docs/images/architecture-dark.svg` (GitHub shows the one that matches the reader's theme).

It shows what is built today, not the full design. Every box and arrow points to the code that proves it, pinned to one commit (`meta.repository.revision` in the spec). [Archify](https://github.com/tt-a1i/archify) checked each reference, laid the diagram out, and failed it if an arrow ran through a box or a label was cut off.

| File | What it is |
|---|---|
| `scope-architecture.json` | The diagram spec: 16 components, the AWS region, 19 connections, 22 source references and three notes (cost, safety, not built yet). Box positions are pinned so the layout stays put. |
| `subset.py` | Makes four small static fonts (Inter 400 and 600, Manrope 700, Source Code Pro 500) holding only the characters the diagram uses. |
| `restyle.py` | Applies Scope's brand guide (§7: nodes coloured by layer) to Archify's SVG export and embeds those fonts. Tinted fills on light; outlines only on dark, because tints turn brown on a dark background. |

## Rebuild it after the architecture changes

These are builder tools, not project dependencies: Archify is a Claude Code skill, and `subset.py` needs `fonttools` and `brotli` in a throwaway virtual environment. Nothing here runs in CI.

1. Edit `scope-architecture.json`: components, connections, the source references, and `meta.repository.revision` (the commit on `main` the references are checked against).
2. Build and check it. `finalize` must pass every gate.

```bash
node ~/.claude/skills/archify/bin/archify.mjs finalize architecture docs/architecture/diagram/scope-architecture.json /tmp/arch/scope-architecture.html --repo-root . --quality showcase --out-dir /tmp/arch/review --json
```

3. Export both themes. Set `ARCHIFY_CHROME` to a Chrome or Chromium binary first.

```bash
node ~/.claude/skills/archify/bin/export-svg.mjs /tmp/arch/scope-architecture.html /tmp/arch/light.svg light
```

```bash
node ~/.claude/skills/archify/bin/export-svg.mjs /tmp/arch/scope-architecture.html /tmp/arch/dark.svg dark
```

4. Make the fonts. `apps/web/node_modules` must be installed (`pnpm install`).

```bash
python -I docs/architecture/diagram/subset.py apps/web/node_modules /tmp/arch/fonts /tmp/arch/light.svg /tmp/arch/dark.svg
```

5. Restyle into the README images.

```bash
python3 docs/architecture/diagram/restyle.py /tmp/arch/light.svg docs/images/architecture-light.svg tinted /tmp/arch/fonts
```

```bash
python3 docs/architecture/diagram/restyle.py /tmp/arch/dark.svg docs/images/architecture-dark.svg tinted-dark /tmp/arch/fonts
```

The same inputs give byte-identical images. Look at both before committing: `restyle.py` places the region label on the top border at fixed coordinates, so a new layout may need that line adjusted.

Other looks the owner was shown: `outlined` (white cards, coloured outlines) and `quiet` (grey arrows, colour only on the cards). The owner chose `tinted` on 2026-12-08.
