"""Restyle an Archify SVG export with Scope's brand tokens (docs/brand-guide.md).

usage: restyle.py <in.svg> <out.svg> <outlined|tinted|quiet>[-dark] <fonts-dir>

<fonts-dir> holds the small fonts subset.py makes. See README.md in this folder.
"""

import base64
import re
import sys
from pathlib import Path

ORANGE, BLUE, YELLOW, YEDGE, LILAC = "#FF9900", "#5C95EE", "#FFF100", "#EDDD0C", "#D27FE3"
LIGHT = {"canvas": "#FCFCFC", "card": "#FFFFFF", "ink": "#171717", "ink2": "#525252",
         "ink3": "#6B6B6B", "line": "#8A8A8A", "hair": "#E5E5E5"}  # fmt: skip
DARK = {"canvas": "#141414", "card": "#1C1C1C", "ink": "#EDEDED", "ink2": "#A1A1A1",
        "ink3": "#8C8C8C", "line": "#8C8C8C", "hair": "#2E2E2E"}  # fmt: skip

# Layer colours (brand guide §7): app blue, data and pipeline yellow, AWS services orange,
# AI lilac, outside Scope grey (None: the theme's muted ink).
LAYER = {
    "web": BLUE,
    "api": YEDGE, "pipeline": YEDGE, "lake": YEDGE, "ops": YEDGE, "worker": YEDGE,
    "cdn": ORANGE, "cognito": ORANGE, "scheduler": ORANGE, "receiver": ORANGE, "queue": ORANGE,
    "agents": LILAC, "bedrock": LILAC,
    "owner": None, "crm": None, "slack": None,
}  # fmt: skip

EDGE_LABEL = re.compile(
    r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" rx="3" class="c-mask"/>'
    r'(\s*)<text x="([\d.]+)" y="([\d.]+)"( class="t-edge-[^"]*" )font-size="10"([^>]*)>'
)
REGION_MASK = re.compile(
    r'(<rect data-graph-role="structural-frame-label-mask" )'
    r'x="[\d.]+" y="[\d.]+" width="[\d.]+" height="[\d.]+"'
)
REGION_TEXT = re.compile(
    r'(<text data-boundary-label="" )x="[\d.]+" y="[\d.]+"([^>]*)font-size="9"'
)


def font_face(path: Path, family: str, weight: str) -> str:
    data = base64.b64encode(path.read_bytes()).decode()
    return (
        f"@font-face{{font-family:'{family}';font-weight:{weight};font-style:normal;"
        f"src:url(data:font/woff2;base64,{data}) format('woff2');}}"
    )


def node_rules(t: dict, tint: bool, dark: bool) -> str:
    rules = []
    for node, colour in LAYER.items():
        c = colour or t["ink3"]
        # Tints turn brown on a dark background, so dark keeps outlines only.
        pct = 16 if tint and not dark else 0
        fill = f"color-mix(in srgb,{YELLOW if c == YEDGE else c} {pct}%,{t['card']})"
        width = "1.25px" if tint else "1.5px"
        sel = f"[data-node-id='{node}']"
        rules.append(
            f"{sel}>rect:not(.c-mask){{fill:{fill}!important;stroke:{c}!important;"
            f"stroke-width:{width}!important;rx:12px;}}"
            f"{sel}>rect.c-mask{{rx:12px;fill:{t['card']}!important;}}"
            f"{sel} .semantic-sigil{{stroke:{c}!important;color:{c}!important;}}"
            f"{sel} .semantic-sigil *{{stroke:{c}!important;}}"
        )
    return "".join(rules)


def stylesheet(t: dict, faces: str, quiet: bool, rules: str) -> str:
    sv = "svg[data-theme]"
    emphasis, security = (t["line"], t["line"]) if quiet else (ORANGE, BLUE)
    lines = [
        faces,
        f"{sv}{{--bg:{t['canvas']};--grid:{t['canvas']};--canvas-dot:transparent;"
        f"--text:{t['ink']};--text-muted:{t['ink2']};--text-faint:{t['ink3']};",
        f" --mask:{t['card']};--lane-stroke:{t['hair']};--arrow:{t['line']};"
        f"--arrow-emphasis:{emphasis};--arrow-security:{security};--arrow-dashed:{LILAC};"
        f"--edge-label:{t['ink2']};",
        f" --cloud-stroke:{ORANGE};background:{t['canvas']}!important;}}",
        f"{sv} .c-grid,{sv} [class*='canvas-dot']{{display:none!important;}}",
        f"{sv} text{{font-family:Inter,system-ui,sans-serif!important;fill:{t['ink2']};}}",
        f"{sv} text.t-primary{{font-family:Manrope,Inter,sans-serif!important;"
        f"font-weight:700!important;fill:{t['ink']}!important;letter-spacing:-0.01em;}}",
        f"{sv} text.t-muted{{fill:{t['ink2']}!important;}}",
        f"{sv} g[data-edge-from] text{{font-family:'Source Code Pro',ui-monospace,monospace"
        f"!important;font-weight:500!important;fill:{t['ink2']}!important;}}",
        f"{sv} g[data-edge-from]>rect.c-mask{{fill:{t['card']}!important;"
        f"stroke:{t['hair']}!important;rx:999px;}}",
        f"{sv} .c-region{{fill:transparent!important;stroke:{ORANGE}!important;"
        f"stroke-width:1px!important;rx:12px;}}",
        f"{sv} [data-graph-role='structural-frame-label-mask']{{fill:{t['card']}!important;"
        f"stroke:{ORANGE}!important;stroke-width:1px!important;rx:10px;}}",
        f"{sv} text.t-cloud{{font-family:Inter,sans-serif!important;fill:{t['ink']}!important;"
        f"font-weight:600!important;}}",
        f"{sv} rect[fill='#f4f5f7'],{sv} rect[fill='#020617']{{fill:{t['canvas']}!important;}}",
        f"{sv} [data-legend]{{display:none!important;}}",
        rules,
    ]
    return "\n" + "\n".join(lines) + "\n"


def legend(t: dict, width: float, height: float) -> str:
    """Scope's own key: colour in a shape, neutral words (brand guide §2)."""
    y = height - 26
    items = [
        ("App", BLUE),
        ("Data and pipeline", YEDGE),
        ("AWS service", ORANGE),
        ("AI, off until turned on", LILAC),
        ("Outside Scope", t["ink3"]),
    ]
    x, parts = 40, [f'<text x="40" y="{y - 18}" class="t-primary" font-size="12">Key</text>']
    for label, c in items:
        parts.append(
            f'<rect x="{x}" y="{y - 9}" width="16" height="10" rx="3" fill="{t["card"]}" '
            f'stroke="{c}" stroke-width="1.5"/>'
            f'<text x="{x + 22}" y="{y}" font-size="10.5" fill="{t["ink2"]}">{label}</text>'
        )
        x += 22 + len(label) * 6.2 + 26
    parts.append(
        f'<text x="{width - 40}" y="{y}" font-size="10" text-anchor="end" fill="{t["ink3"]}" '
        "style=\"font-family:'Source Code Pro',monospace!important\">"
        "github.com/saltylvn/scope</text>"
    )
    return "<g data-scope-key=''>" + "".join(parts) + "</g>"


def grow_edge_label(m: re.Match) -> str:
    """Edge labels about 15% larger so they read at README width; each pill keeps its centre."""
    rx, ry, rw, rh = (float(m.group(i)) for i in (1, 2, 3, 4))
    k = 1.15
    w2, h2 = rw * k + 2, 17.0
    cx, cy = rx + rw / 2, ry + rh / 2
    rest = re.sub(
        r'textLength="([\d.]+)"', lambda t: f'textLength="{float(t.group(1)) * k:.1f}"', m.group(9)
    )
    return (
        f'<rect x="{cx - w2 / 2:.1f}" y="{cy - h2 / 2:.1f}" width="{w2:.1f}" height="{h2}" '
        f'rx="3" class="c-mask"/>{m.group(5)}'
        f'<text x="{m.group(6)}" y="{float(m.group(7)) + 0.6:.1f}"{m.group(8)}'
        f'font-size="11.5"{rest}>'
    )


def restyle(s: str, variant: str, fonts: Path) -> str:
    dark, quiet, tint = "dark" in variant, "quiet" in variant, "tinted" in variant
    t = DARK if dark else LIGHT
    # Small static fonts from subset.py: only the weights and characters the diagram uses.
    faces = "".join(
        [
            font_face(fonts / "inter-400.woff2", "Inter", "400"),
            font_face(fonts / "inter-600.woff2", "Inter", "500 900"),
            font_face(fonts / "manrope-700.woff2", "Manrope", "700"),
            font_face(fonts / "scp-500.woff2", "Source Code Pro", "500"),
        ]
    )
    # Archify's own embedded fonts are replaced by ours, and a README image never moves,
    # so its font faces and animation keyframes are dead weight.
    s = re.sub(r"@font-face\s*\{[^}]*\}", "", s)
    s = re.sub(r"@keyframes[^{]*\{(?:[^{}]*\{[^}]*\})*[^}]*\}", "", s)

    m = re.search(r'viewBox="0 0 (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)"', s)
    if m is None:
        raise SystemExit("no viewBox: is this an Archify SVG export?")
    key = legend(t, float(m.group(1)), float(m.group(2)))
    css = stylesheet(t, faces, quiet, node_rules(t, tint, dark))

    s = EDGE_LABEL.sub(grow_edge_label, s)
    # Region label: a roomier pill on the top border, clear of the sign-in and HTTPS arrows.
    s = REGION_MASK.sub(r'\1x="430" y="294" width="236" height="20"', s)
    s = REGION_TEXT.sub(r'\1x="442" y="308"\2font-size="10"', s)
    s = s.replace('data-theme="light"', f'data-theme="{"dark" if dark else "light"}"', 1)
    s = s.replace("</svg>", f"<style>{css}</style>{key}</svg>")
    return s.replace('data-animation="trace"', 'data-animation="none"', 1)


def main() -> None:
    src, out, variant, fonts = sys.argv[1:5]
    s = restyle(Path(src).read_text(), variant, Path(fonts))
    Path(out).write_text(s)
    print(out, len(s))


if __name__ == "__main__":
    main()
