/* global document, window, performance, requestAnimationFrame, setTimeout, console, process */
// Silent walkthrough of the Scope demo for a small business owner (docs/demo/README.md).
// Records the local production build with Playwright; captions and a pointer are drawn on the page.
// Usage (from apps/web, with `pnpm build && pnpm preview --port 4173` running):
//   node scripts/record-walkthrough.mjs <output-dir>
// then convert the .webm it prints to MP4 with the ffmpeg line in docs/demo/README.md.
import { chromium } from "@playwright/test";

const BASE = process.env.SCOPE_DEMO_URL ?? "http://localhost:4173/cedar-pine-home";
const OUT = process.argv[2];
if (!OUT) {
  console.error("usage: node scripts/record-walkthrough.mjs <output-dir>");
  process.exit(2);
}
const W = 1440, H = 900;

const OVERLAY = `
(() => {
  if (document.getElementById("vt-root")) return;
  const css = document.createElement("style");
  css.textContent = \`
    #vt-cap { position: fixed; left: 50%; bottom: 36px; transform: translate(-50%, 12px);
      max-width: 980px; width: max-content; padding: 18px 28px 18px 24px; border-radius: 14px;
      background: rgba(20,20,22,.94); color: #fff; font: 500 27px/1.35 Inter, system-ui, sans-serif;
      letter-spacing: -.01em; border-left: 6px solid #ff9900; box-shadow: 0 12px 40px rgba(0,0,0,.28);
      opacity: 0; transition: opacity .45s ease, transform .45s ease; z-index: 2147483646; pointer-events: none; }
    #vt-cap.on { opacity: 1; transform: translate(-50%, 0); }
    #vt-cap small { display: block; font-weight: 400; font-size: 20px; color: #cbd5e1; margin-top: 4px; }
    #vt-ptr { position: fixed; left: 0; top: 0; width: 26px; height: 26px; margin: -13px 0 0 -13px;
      border-radius: 50%; background: rgba(255,153,0,.35); border: 3px solid #ff9900;
      transition: opacity .3s, left .9s cubic-bezier(.4,0,.2,1), top .9s cubic-bezier(.4,0,.2,1);
      z-index: 2147483647; pointer-events: none; }
    #vt-ptr.tap::after { content: ""; position: absolute; inset: -14px; border-radius: 50%;
      border: 3px solid #ff9900; animation: vt-ring .6s ease-out forwards; }
    @keyframes vt-ring { from { opacity: 1; transform: scale(.4) } to { opacity: 0; transform: scale(1.3) } }
    .vt-glow { outline: 4px solid rgba(255,153,0,.85) !important; outline-offset: 6px; border-radius: 10px;
      transition: outline-color .3s; }
    #vt-card { position: fixed; inset: 0; display: flex; flex-direction: column; justify-content: center;
      padding: 0 140px; background: #141416; color: #fff; z-index: 2147483645;
      font-family: Inter, system-ui, sans-serif; opacity: 0; transition: opacity .6s ease; }
    #vt-card.on { opacity: 1; }
    #vt-card .logo { display: grid; grid-template-columns: 26px 26px; gap: 5px; margin-bottom: 40px; }
    #vt-card .logo i { width: 26px; height: 26px; border-radius: 6px; }
    #vt-card h1 { font-size: 92px; line-height: 1; margin: 0 0 28px; letter-spacing: -.035em; font-weight: 700; }
    #vt-card p { font-size: 36px; line-height: 1.35; margin: 0; color: #e2e8f0; max-width: 1000px; }
    #vt-card .meta { margin-top: 48px; font-size: 22px; color: #94a3b8; }
  \`;
  document.head.appendChild(css);
  const root = document.createElement("div"); root.id = "vt-root";
  root.innerHTML = '<div id="vt-cap"></div><div id="vt-ptr" style="left:720px;top:520px;opacity:0"></div>';
  document.body.appendChild(root);
})();
`;

async function overlay(p) { await p.evaluate(OVERLAY); }

async function caption(p, text, sub = "") {
  await p.evaluate(([t, s]) => {
    const c = document.getElementById("vt-cap");
    c.classList.remove("on");
    setTimeout(() => { c.innerHTML = t + (s ? `<small>${s}</small>` : ""); c.classList.add("on"); }, 250);
  }, [text, sub]);
  await p.waitForTimeout(700);
}

async function hideCaption(p) {
  await p.evaluate(() => document.getElementById("vt-cap").classList.remove("on"));
  await p.waitForTimeout(450);
}

async function pointAt(p, loc, { glow = false } = {}) {
  await loc.scrollIntoViewIfNeeded();
  const b = await loc.boundingBox();
  await p.evaluate(([x, y]) => {
    const ptr = document.getElementById("vt-ptr");
    ptr.style.opacity = "1"; ptr.style.left = x + "px"; ptr.style.top = y + "px";
  }, [b.x + Math.min(b.width / 2, 120), b.y + b.height / 2]);
  await p.waitForTimeout(950);
  if (glow) await loc.evaluate((el) => el.classList.add("vt-glow"));
}

async function hidePointer(p) {
  await p.evaluate(() => { const ptr = document.getElementById("vt-ptr"); if (ptr) ptr.style.opacity = "0"; });
}

async function unglow(p) {
  await p.evaluate(() => document.querySelectorAll(".vt-glow").forEach((e) => e.classList.remove("vt-glow")));
}

async function tap(p, loc) {
  await pointAt(p, loc);
  await p.evaluate(() => {
    const ptr = document.getElementById("vt-ptr");
    ptr.classList.remove("tap"); void ptr.offsetWidth; ptr.classList.add("tap");
  });
  await p.waitForTimeout(250);
  await loc.click();
}

// The app scrolls inside <main>; fall back to the window if it ever does not.
async function smoothScroll(p, y, ms = 1400) {
  await p.evaluate(([to, dur]) => new Promise((done) => {
    const m = document.querySelector("main");
    const el = m && m.scrollHeight > m.clientHeight + 4 ? m : document.scrollingElement;
    window.scrollTo(0, 0);
    const from = el.scrollTop, t0 = performance.now();
    const step = (t) => {
      const k = Math.min((t - t0) / dur, 1), e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      el.scrollTop = from + (to - from) * e;
      if (k < 1) requestAnimationFrame(step);
      else done();
    };
    requestAnimationFrame(step);
  }), [y, ms]);
  await p.waitForTimeout(300);
}

/** Scroll so the element's top sits `offset` px below the top of the window. */
async function scrollToEl(p, loc, offset = 110, ms = 1400) {
  const y = await loc.evaluate((node, off) => {
    const m = document.querySelector("main");
    const el = m && m.scrollHeight > m.clientHeight + 4 ? m : document.scrollingElement;
    return el.scrollTop + node.getBoundingClientRect().top - off;
  }, offset);
  await smoothScroll(p, y, ms);
}

async function card(p, html, ms) {
  await p.evaluate((h) => {
    let c = document.getElementById("vt-card");
    if (!c) { c = document.createElement("div"); c.id = "vt-card"; document.body.appendChild(c); }
    c.innerHTML = h; requestAnimationFrame(() => c.classList.add("on"));
  }, html);
  await p.waitForTimeout(ms);
}

async function uncard(p) {
  await p.evaluate(() => document.getElementById("vt-card")?.classList.remove("on"));
  await p.waitForTimeout(700);
  await p.evaluate(() => document.getElementById("vt-card")?.remove());
}

const LOGO = '<div class="logo"><i style="background:#ff9900"></i><i style="background:#5c95ee"></i><i style="background:#d27fe3"></i><i style="background:#fff100"></i></div>';

(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({
    viewport: { width: W, height: H },
    recordVideo: { dir: OUT, size: { width: W, height: H } },
    colorScheme: "light",
  });
  const p = await ctx.newPage();

  // Title card, drawn over the loading overview.
  await p.goto(`${BASE}/overview`);
  await overlay(p);
  await card(p, `${LOGO}<h1>Scope</h1><p>Every morning, see how your business is doing and what needs you today, straight from the CRM you already use.</p><div class="meta">A 2-minute tour on a made-up home services company</div>`, 4800);
  await p.waitForSelector("text=Pace against this quarter's goal", { timeout: 30000 });
  await uncard(p);

  // 1. Overview: the quarter at a glance.
  await caption(p, "Open Scope with your coffee: is this quarter on track?");
  await pointAt(p, p.getByText("Pace against this quarter's goal").locator("xpath=ancestor::section[1]").first(), { glow: true });
  await p.waitForTimeout(2600);
  await caption(p, "$106K won so far, about $82K more likely to close.", "Together that covers the $188K goal for the quarter.");
  await p.waitForTimeout(3600);
  await unglow(p);
  await caption(p, "Below that: the few things that need you this week.");
  await smoothScroll(p, 520);
  await pointAt(p, p.getByText("4 stale deals, 3 past due"), {});
  await p.waitForTimeout(2600);
  await pointAt(p, p.getByText(/Typical first reply .* waiting/));
  await caption(p, "Three new leads are still waiting for a call back.", "Scope counts business hours only, so nights and weekends don't skew it.");
  await p.waitForTimeout(3400);

  // 2. Leads.
  await tap(p, p.getByRole("link", { name: "Open leads" }));
  await p.waitForSelector("text=Leads still waiting");
  await overlay(p);
  await caption(p, "Leads: who has waited too long, and for how long.");
  await p.waitForTimeout(800);
  const overdue = p.getByRole("row").filter({ hasText: "Overdue" }).first();
  await pointAt(p, overdue, { glow: true });
  await p.waitForTimeout(3200);
  await unglow(p);

  // 3. Clients.
  await tap(p, p.getByRole("link", { name: "Clients", exact: true }).first());
  await p.waitForSelector("text=Client health");
  await overlay(p);
  await caption(p, "Clients who have gone quiet are flagged, with the reason.");
  const atRisk = p.getByRole("row").filter({ hasText: "At risk" }).first();
  await pointAt(p, atRisk, { glow: true });
  await p.waitForTimeout(3600);
  await unglow(p);

  // 4. Weekly review.
  await tap(p, p.getByRole("link", { name: "Weekly review" }).first());
  await p.waitForSelector("text=Top changes");
  await overlay(p);
  await caption(p, "Every Monday: what changed last week, against a normal week for you.");
  await pointAt(p, p.getByText(/^Revenue won: \$27,100/), { glow: true });
  await p.waitForTimeout(2600);
  await unglow(p);
  await pointAt(p, p.getByText(/^Deals lost: 3/), { glow: true });
  await caption(p, "The good news and the worrying trends, side by side.");
  await p.waitForTimeout(3000);
  await unglow(p);

  // 5. How the AI works: the loop and the connections map.
  await card(p, `${LOGO}<h1>How the AI works</h1><p>Small agents that run on a schedule, read your numbers, and draft the work. You approve every change.</p>`, 4200);
  await p.getByRole("link", { name: "How AI helps" }).first().evaluate((a) => a.click());
  await p.waitForSelector("svg[role=img]");
  await smoothScroll(p, 0, 10);
  await p.waitForTimeout(800);
  await uncard(p);
  const loop = p.getByRole("img", { name: /one loop/ });
  await hidePointer(p);
  await scrollToEl(p, loop, 110, 1000);
  await caption(p, "Each agent runs one loop, on its own schedule.", "It wakes up, reads your CRM, applies rules or AI, and checks its own work.");
  await p.waitForTimeout(6800);
  await caption(p, "Then it drafts the work and waits for you.", "Nothing in your CRM changes until you approve.");
  await p.waitForTimeout(6600);
  const map = p.getByRole("img", { name: /connects to/ });
  await scrollToEl(p, map, 110, 1600);
  await caption(p, "How Scope connects: it runs in your own AWS account.", "Connectors only read from Pipedrive. Other tools join only if you allow them.");
  await p.waitForTimeout(6000);
  await caption(p, "AI runs on Amazon Bedrock, inside guardrails.", "Approved models only, a monthly budget with a hard stop, and no change without approval.");
  await p.waitForTimeout(6000);
  await hideCaption(p);

  // 6. Approvals.
  await smoothScroll(p, 0, 900);
  await tap(p, p.getByRole("link", { name: "Approvals" }).first());
  await p.waitForSelector('[data-testid="action"]');
  await caption(p, "Scope's agents draft the follow-ups for you.", "Nothing is sent or changed in your CRM until you say yes.");
  const first = p.getByTestId("action").first();
  await pointAt(p, first, { glow: true });
  await p.waitForTimeout(4000);
  await unglow(p);
  await caption(p, "Approve with one tap. Scope records who approved it, and when.");
  await tap(p, first.getByRole("button", { name: "Approve" }));
  await p.waitForTimeout(2200);

  // 7. Agents and time saved.
  await tap(p, p.getByRole("link", { name: "Agents", exact: true }).first());
  await p.waitForSelector('[data-testid="agent"]');
  await overlay(p);
  await caption(p, "See what each agent did, and the time it saved you.");
  await pointAt(p, p.getByTestId("hours-saved"), { glow: true });
  await p.waitForTimeout(3200);
  await unglow(p);
  await caption(p, "You decide which agents run. Switch any of them off or on.");
  const sw = p.getByRole("switch").nth(1);
  await tap(p, sw);
  await p.waitForTimeout(1600);
  await tap(p, p.getByRole("switch").nth(1));
  await p.waitForTimeout(1800);
  await hideCaption(p);

  // 8. The live feed: today's work, ending with the approval just made.
  await tap(p, p.getByRole("link", { name: "How AI helps" }).first());
  await p.waitForSelector("svg[role=img]");
  await p.waitForTimeout(300);
  const feed = p.getByRole("img", { name: /Live feed/ });
  await hidePointer(p);
  await scrollToEl(p, feed, 110, 10);
  await caption(p, "The live feed: what the agents did today, as it happened.");
  await p.waitForTimeout(6500);
  await caption(p, "What waits for you, time saved, and the AI cost.", "Changes made without a person's yes: always zero.");
  await p.waitForTimeout(5500);
  await hideCaption(p);

  // End card.
  await card(p, `${LOGO}<h1>Scope</h1><p>Your numbers every morning. Drafts ready to approve. You stay in charge of every change.</p><div class="meta">Works with HubSpot and Pipedrive &nbsp;·&nbsp; Try the demo: d2xvb8ftrwrxk8.cloudfront.net</div>`, 5500);

  const video = p.video();
  await ctx.close();
  console.log(await video.path());
  await b.close();
})();
