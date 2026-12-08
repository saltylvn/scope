"""Make small static fonts holding only the characters a Scope diagram uses.

usage: subset.py <apps/web/node_modules> <out-dir> <svg>...

Needs fonttools and brotli (a throwaway virtual environment; not a project dependency).
"""

import html
import re
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

# Text that restyle.py adds (the key), beyond what Archify's export already holds.
KEY_TEXT = "Key App Data and pipeline AWS service AI, off until turned on Outside Scope"
EXTRA = KEY_TEXT + " github.com/saltylvn/scope 0123456789"
FONTS = [
    ("@fontsource-variable/inter/files/inter-latin-wght-normal.woff2", 400, "inter-400"),
    ("@fontsource-variable/inter/files/inter-latin-wght-normal.woff2", 600, "inter-600"),
    ("@fontsource-variable/manrope/files/manrope-latin-wght-normal.woff2", 700, "manrope-700"),
    ("@fontsource/source-code-pro/files/source-code-pro-latin-500-normal.woff2", None, "scp-500"),
]


def used_text(svgs: list[str]) -> str:
    chars = set(EXTRA)
    for path in svgs:
        for element in re.findall(r"<text[^>]*>.*?</text>", Path(path).read_text(), re.S):
            chars |= set(html.unescape(re.sub(r"<[^>]+>", "", element)))
    return "".join(sorted(chars))


def main() -> None:
    node_modules, out, svgs = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    out.mkdir(parents=True, exist_ok=True)
    text = used_text(svgs)
    for src, weight, name in FONTS:
        font = TTFont(node_modules / src)
        if weight is not None:
            font = instantiateVariableFont(font, {"wght": weight})
        options = subset.Options()
        options.flavor = "woff2"
        options.layout_features = ["kern", "liga"]
        subsetter = subset.Subsetter(options)
        subsetter.populate(text=text)
        subsetter.subset(font)
        font.recalcTimestamp = False  # same input, same bytes
        font.flavor = "woff2"
        font.save(out / f"{name}.woff2")
    print(len(text), "characters")


if __name__ == "__main__":
    main()
