/**
 * Save an on-screen SVG visual as a PNG slide (2400 x 1350 for a 16:9 visual), for client demos.
 * The saved image is the still version: animation layers are removed and dimmed parts shown in
 * full, so every step of a diagram is readable. Scope's own fonts are embedded when the browser
 * lets us read them; otherwise the image falls back to the system sans-serif.
 */

/** The still SVG markup for a visual: no animation, nothing dimmed, sized for export. */
export function stillSvg(svg: SVGSVGElement, width: number, height: number): string {
  const clone = svg.cloneNode(true) as SVGSVGElement;
  clone.querySelectorAll("[data-anim]").forEach((el) => el.remove());
  clone.querySelectorAll<SVGElement>("[data-dim]").forEach((el) => {
    el.removeAttribute("opacity");
    el.style.removeProperty("opacity");
  });
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("width", String(width));
  clone.setAttribute("height", String(height));
  clone.removeAttribute("class");
  return new XMLSerializer().serializeToString(clone);
}

async function fontCss(): Promise<string> {
  const rules: string[] = [];
  for (const sheet of Array.from(document.styleSheets)) {
    let list: CSSRuleList;
    try {
      list = sheet.cssRules;
    } catch {
      continue; // a stylesheet from another origin
    }
    for (const rule of Array.from(list)) {
      if (!(rule instanceof CSSFontFaceRule)) continue;
      const family = rule.style.getPropertyValue("font-family");
      if (!/Inter|Manrope/.test(family)) continue;
      const range = rule.style.getPropertyValue("unicode-range");
      if (range && !/U\+0(000)?-0?0?FF/i.test(range)) continue; // Latin only, to keep files small
      const url = /url\(["']?([^"')]+)["']?\)/.exec(rule.style.getPropertyValue("src"))?.[1];
      if (!url) continue;
      try {
        const blob = await (await fetch(new URL(url, sheet.href ?? location.href))).blob();
        const data = await new Promise<string>((resolve) => {
          const r = new FileReader();
          r.onload = () => resolve(String(r.result));
          r.readAsDataURL(blob);
        });
        rules.push(
          `@font-face{font-family:${family};src:url(${data});font-weight:${rule.style.getPropertyValue("font-weight") || "100 900"};}`,
        );
      } catch {
        /* the fallback font is fine */
      }
    }
  }
  return rules.join("");
}

function withFonts(markup: string, css: string): string {
  return css ? markup.replace(/<svg([^>]*)>/, `<svg$1><style>${css}</style>`) : markup;
}

export async function savePng(svg: SVGSVGElement, filename: string, scale = 2): Promise<void> {
  const [vw, vh] = (svg.getAttribute("viewBox") ?? "0 0 1200 675").split(/\s+/).slice(2).map(Number) as [
    number,
    number,
  ];
  const markup = withFonts(stillSvg(svg, vw, vh), await fontCss());
  const url = URL.createObjectURL(new Blob([markup], { type: "image/svg+xml" }));
  try {
    const img = new Image();
    await new Promise<void>((resolve, reject) => {
      img.onload = () => resolve();
      img.onerror = () => reject(new Error("The image could not be drawn."));
      img.src = url;
    });
    const canvas = document.createElement("canvas");
    canvas.width = vw * scale;
    canvas.height = vh * scale;
    const g = canvas.getContext("2d");
    if (!g) throw new Error("This browser cannot save images.");
    g.drawImage(img, 0, 0, canvas.width, canvas.height);
    const png = await new Promise<Blob>((resolve, reject) =>
      canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("The image could not be saved."))), "image/png"),
    );
    const a = document.createElement("a");
    a.href = URL.createObjectURL(png);
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  } finally {
    URL.revokeObjectURL(url);
  }
}
