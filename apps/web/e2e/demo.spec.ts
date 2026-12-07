import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { expect, test } from "@playwright/test";

const DEMO = resolve(import.meta.dirname, "../public/demo");
const json = (p: string) => JSON.parse(readFileSync(resolve(DEMO, p), "utf8"));
const companies: { org_id: string; company_name: string }[] = json("companies.json");
const first = companies[0]!;

test.beforeEach(({ page }) => {
  page.on("pageerror", (e) => {
    throw e;
  });
});

test("loads the overview with snapshot numbers and the demo banner", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(new RegExp(`/${first.org_id}/overview$`));
  await expect(page.getByRole("note")).toContainText("demo on generated data");
  await expect(page.locator('[data-metric="won_revenue_qtd"]')).toHaveText(/^\$/);
  await expect(page.getByText("Pace against this quarter's goal")).toBeVisible();
});

const LIGHT = "rgb(252, 252, 252)"; // #FCFCFC, --canvas in styles.css
const DARK = "rgb(20, 20, 20)"; // #141414
const background = (page: import("@playwright/test").Page) =>
  page.evaluate(() => getComputedStyle(document.body).backgroundColor);

for (const scheme of ["light", "dark"] as const) {
  test(`follows the device's ${scheme} setting`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    await page.goto(`/${first.org_id}/overview`);
    await expect(page.locator("html")).toHaveAttribute("data-theme", "system");
    expect(await background(page)).toBe(scheme === "light" ? LIGHT : DARK);
  });
}

test("a pinned theme overrides the device and survives a reload", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto(`/${first.org_id}/overview`);
  const toggle = page.getByRole("button", { name: "Change theme" });
  test.skip(!(await toggle.isVisible()), "the switch is in the top bar on wider screens");
  await toggle.click(); // System → Light
  await toggle.click(); // Light → Dark
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  expect(await background(page)).toBe(DARK);
  await page.reload();
  expect(await background(page)).toBe(DARK);
});

test("DuckDB in the browser computes the same counts as the snapshot", async ({ page }) => {
  const snapshot = json(`${first.org_id}/snapshot.json`);
  await page.goto(`/${first.org_id}/pipeline`);
  const deals = page.getByRole("table", { name: "Open deals" });
  await expect(deals.locator("tbody tr").first()).toBeVisible({ timeout: 45_000 });

  for (const id of ["stale_deals", "past_due_deals"]) {
    await page.locator(`[data-metric="${id}"]`).click();
    const panel = page.getByRole("region", { name: "Records" });
    await expect(panel.getByTestId("range")).toHaveText(new RegExp(`of ${snapshot.metrics[id]}$`));
    await panel.getByRole("button", { name: "Close records" }).click();
  }
});

test("every screen renders for every company without errors", async ({ page }) => {
  for (const c of companies) {
    for (const screen of ["overview", "pipeline", "leads", "clients", "review", "readiness", "settings"]) {
      await page.goto(`/${c.org_id}/${screen}`);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expect(page.getByRole("navigation", { name: "Breadcrumbs" })).toContainText(c.company_name);
      // Let the screen's own requests finish before leaving it: Safari reports a fetch cut off by
      // navigation as a page error ("cannot load … due to access control checks").
      await page.waitForLoadState("networkidle");
    }
  }
  await page.goto("/architecture");
  await expect(page.getByRole("heading", { name: "How this demo works" })).toBeVisible();
});

test("the page fits the screen: no sideways scrolling", async ({ page }) => {
  await page.goto(`/${first.org_id}/overview`);
  await expect(page.locator('[data-metric="won_revenue_qtd"]')).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});

test("navigation works on phones, tablets and desktops", async ({ page }) => {
  await page.goto(`/${first.org_id}/overview`);
  // Phones get tabs under the top bar; tablets and desktops get the side menu.
  // Wait for whichever menu this size shows: `isVisible()` does not wait, so checking it before
  // the page has drawn picked the hidden desktop menu on phones.
  const nav = page.getByRole("navigation", { name: /^(Screens|Main)$/ }).filter({ visible: true });
  await nav.getByRole("link", { name: "Clients" }).click();
  await expect(page).toHaveURL(/\/clients$/);
  await expect(page.getByRole("table", { name: "Client health" })).toBeVisible({ timeout: 45_000 });
});

test("form fields are at least 16px on touch screens, so iPhone and iPad Safari do not zoom", async ({ page, hasTouch }) => {
  test.skip(!hasTouch, "touch screens only");
  await page.goto(`/${first.org_id}/overview`);
  const size = await page.locator("select").first().evaluate((el) => getComputedStyle(el).fontSize);
  expect(parseFloat(size)).toBeGreaterThanOrEqual(16);
});
