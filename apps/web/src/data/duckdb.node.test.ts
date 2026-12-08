/**
 * The browser's SQL path, run in Node with the same DuckDB-Wasm engine: load every demo company's
 * Arrow marts through `openCompany`, compute every metric, and check each equals the snapshot the
 * Python pipeline wrote. Needs `make demo-data` (the Makefile's `test` target runs it first).
 *
 * @vitest-environment node
 */
import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, resolve } from "node:path";

import { beforeAll, describe, expect, it } from "vitest";

import { answerRule, ASK_DOC, match, sameFigure } from "./ask";
import { type ArrowConnection, type CompanyDb, openCompany } from "./engine";
import type { AskAnswer, Company, MetricDef, Snapshot } from "./types";

const DEMO = resolve(__dirname, "../../../../dist/demo");
const require = createRequire(import.meta.url);
const read = <T,>(path: string): T => JSON.parse(readFileSync(resolve(DEMO, path), "utf8")) as T;

async function engine() {
  const duckdb = require("@duckdb/duckdb-wasm/dist/duckdb-node-blocking.cjs");
  const dist = dirname(require.resolve("@duckdb/duckdb-wasm/dist/duckdb-eh.wasm"));
  const db = await duckdb.createDuckDB(
    {
      mvp: { mainModule: `${dist}/duckdb-mvp.wasm`, mainWorker: `${dist}/duckdb-node-mvp.worker.cjs` },
      eh: { mainModule: `${dist}/duckdb-eh.wasm`, mainWorker: `${dist}/duckdb-node-eh.worker.cjs` },
    },
    new duckdb.VoidLogger(),
    duckdb.NODE_RUNTIME,
  );
  await db.instantiate();
  const setup = db.connect();
  // As in the browser: never reach out for extensions. A query that needs one fails here.
  setup.query("SET autoinstall_known_extensions = false");
  setup.query("SET autoload_known_extensions = false");
  return (): ArrowConnection => {
    const c = db.connect();
    return {
      query: async (sql) => c.query(sql),
      insertArrowFromIPCStream: async (buffer, options) => c.insertArrowFromIPCStream(buffer, options),
    };
  };
}

describe.skipIf(process.env.SKIP_DEMO_DATA === "1")("DuckDB-Wasm over the demo marts", () => {
  let companies: Company[];
  let metrics: MetricDef[];
  const dbs = new Map<string, CompanyDb>();

  beforeAll(async () => {
    if (!existsSync(resolve(DEMO, "companies.json"))) {
      throw new Error(`No demo data at ${DEMO}. Run \`make demo-data\` first.`);
    }
    companies = read<Company[]>("companies.json");
    metrics = read<{ metrics: MetricDef[] }>("metrics.json").metrics;
    const connect = await engine();
    for (const c of companies) {
      const snap = read<Snapshot>(`${c.org_id}/snapshot.json`);
      const marts = snap.marts.map((name) => ({
        name,
        bytes: new Uint8Array(readFileSync(resolve(DEMO, c.org_id, "marts", `${name}.arrow`))),
      }));
      dbs.set(c.org_id, await openCompany(connect(), c.org_id, marts));
    }
  }, 60_000);

  it("every metric equals the Python snapshot, for every company", async () => {
    for (const c of companies) {
      const snap = read<Snapshot>(`${c.org_id}/snapshot.json`);
      for (const m of metrics) {
        const [row] = await dbs.get(c.org_id)!.query(m.sql);
        const want = snap.metrics[m.id];
        if (want === null) expect(row?.value, `${c.org_id} ${m.id}`).toBeNull();
        // Money may differ by a cent: the two engines add floating-point amounts in a different order.
        else expect(Math.abs(Number(row?.value) - want!), `${c.org_id} ${m.id}`).toBeLessThanOrEqual(m.unit === "usd" ? 0.011 : 1e-6);
      }
    }
  });

  it("every records query runs and drill-down counts match counted metrics", async () => {
    for (const c of companies) {
      const db = dbs.get(c.org_id)!;
      const snap = read<Snapshot>(`${c.org_id}/snapshot.json`);
      for (const m of metrics.filter((x) => x.records)) {
        const rows = await db.query(m.records!);
        if (m.unit === "count") expect(rows.length, `${c.org_id} ${m.id}`).toBe(snap.metrics[m.id]);
      }
    }
  });

  it("companies are isolated: each connection sees only its own marts", async () => {
    const [a, b] = companies;
    const nameA = await dbs.get(a!.org_id)!.query("SELECT company_name FROM meta");
    const nameB = await dbs.get(b!.org_id)!.query("SELECT company_name FROM meta");
    expect(nameA[0]?.company_name).toBe(a!.company_name);
    expect(nameB[0]?.company_name).toBe(b!.company_name);
  });

  it("rows are plain values: no BigInt, dates as ISO strings, lists as arrays", async () => {
    const db = dbs.get(companies[0]!.org_id)!;
    const [deal] = await db.query("SELECT amount, close_date, created_at, days_since_touch FROM deals LIMIT 1");
    expect(typeof deal?.amount).toBe("number");
    expect(deal?.close_date).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(deal?.created_at).toMatch(/^\d{4}-\d{2}-\d{2}T.*Z$/);
    expect(typeof deal?.days_since_touch).toBe("number");
    const [client] = await db.query("SELECT reasons FROM clients WHERE health = 'red'");
    expect(Array.isArray(client?.reasons)).toBe(true);
  });

  it("a saved goal reruns pace and the gap with the catalogue's own SQL (4.1)", async () => {
    const c = companies.at(-1)!;
    const db = dbs.get(c.org_id)!;
    const snap = read<Snapshot>(`${c.org_id}/snapshot.json`);
    const goal = snap.goals![0]!;
    const goalMetrics = metrics.filter((m) => /\bgoals\b/.test(m.sql));
    expect(goalMetrics.map((m) => m.id).sort()).toEqual(["goal_gap", "pace", "revenue_goal"]);
    const value = async (id: string) => Number((await db.query(metrics.find((m) => m.id === id)!.sql))[0]?.value);
    await db.replaceGoals([{ ...goal, target: goal.target * 2 }]);
    try {
      expect(await value("revenue_goal")).toBe(goal.target * 2);
      // pace is stored rounded to 4 decimals, so halving the stored value and re-rounding the
      // query can differ by up to 1e-4 depending on the demo date: compare at that precision.
      expect(Math.abs((await value("pace")) - snap.metrics.pace! / 2)).toBeLessThanOrEqual(1e-4);
    } finally {
      await db.replaceGoals([goal]);
    }
    expect(await value("pace")).toBeCloseTo(snap.metrics.pace!, 6);
    await expect(db.replaceGoals([{ ...goal, period: "2026-Q4'); DROP TABLE deals; --" }])).rejects.toThrow("not a valid goal");
  });

  it("ask-your-data: the browser answers the 20 benchmark questions exactly as Python does (6.3)", async () => {
    expect(ASK_DOC.benchmark).toHaveLength(20);
    for (const c of companies) {
      const db = dbs.get(c.org_id)!;
      const want = read<AskAnswer[]>(`${c.org_id}/ask-answers.json`);
      for (const [i, item] of ASK_DOC.benchmark.entries()) {
        const rule = match(item.question);
        expect(rule?.id, item.question).toBe(item.rule);
        const got = await answerRule((sql) => db.query(sql), item.question, rule!);
        expect(sameFigure(got.figure, want[i]!.figure), `${c.org_id}: ${item.question}`).toBe(true);
        expect(got.period, item.question).toBe(want[i]!.period);
      }
    }
  });

  it("refuses unsafe company and mart names", async () => {
    const fake = { query: async () => { throw new Error("not reached"); }, insertArrowFromIPCStream: async () => {} };
    await expect(openCompany(fake as unknown as ArrowConnection, 'x"; DROP', [])).rejects.toThrow("unsafe name");
  });
});
