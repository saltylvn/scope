import type { Table } from "apache-arrow";

import { askViewStatements } from "./ask";
import { rows } from "./normalize";
import type { Goal, Row } from "./types";

/** The part of a DuckDB-Wasm connection Scope uses; the browser and the Node test both fit it. */
export interface ArrowConnection {
  query(sql: string): Promise<Table>;
  insertArrowFromIPCStream(
    buffer: Uint8Array,
    options: { schema: string; name: string },
  ): Promise<void>;
}

export interface Mart {
  name: string;
  bytes: Uint8Array;
}

const SAFE_NAME = /^[a-z0-9][a-z0-9_-]*$/;
const PERIOD = /^\d{4}-Q[1-4]$/;
const METRIC = /^[a-z_]+$/;

/** A goal as SQL literals, refusing anything that is not exactly a goal. */
function goalValues(g: Goal): string {
  if (!PERIOD.test(g.period) || !METRIC.test(g.metric) || !Number.isFinite(g.target)) {
    throw new Error("not a valid goal");
  }
  const owner = g.owner_id === null ? "NULL" : `'${g.owner_id.replace(/'/g, "''")}'`;
  return `('${g.period}', '${g.metric}', ${Number(g.target)}, ${owner})`;
}

/**
 * Load one company's marts into its own schema and point the connection's search path at it,
 * so metric SQL uses the plain mart names (`deals`, `meta`), exactly as in the Python tests.
 * One connection per company: two companies' marts never meet in one query.
 */
export async function openCompany(conn: ArrowConnection, org: string, marts: Mart[]) {
  for (const name of [org, ...marts.map((m) => m.name)]) {
    if (!SAFE_NAME.test(name)) throw new Error(`unsafe name: ${name}`);
  }
  await conn.query(`CREATE SCHEMA IF NOT EXISTS "${org}"`);
  for (const mart of marts) {
    await conn.query(`DROP TABLE IF EXISTS "${org}"."${mart.name}"`);
    await conn.insertArrowFromIPCStream(mart.bytes, { schema: org, name: mart.name });
  }
  // The approved views for ask-your-data (6.1), over this company's marts only.
  for (const statement of askViewStatements(org)) await conn.query(statement);
  await conn.query(`SET search_path = '"${org}"'`);
  return {
    async query(sql: string): Promise<Row[]> {
      return rows(await conn.query(sql));
    },
    /** Put saved goals in place of the ones the marts were built with (task 4.1). Metric SQL
     * then reads them exactly as the pipeline would at its next run. */
    async replaceGoals(goals: Goal[]): Promise<void> {
      const values = goals.map(goalValues);
      await conn.query(
        `CREATE OR REPLACE TABLE "${org}"."goals" (period VARCHAR, metric VARCHAR, target DOUBLE, owner_id VARCHAR)`,
      );
      if (values.length) await conn.query(`INSERT INTO "${org}"."goals" VALUES ${values.join(", ")}`);
    },
  };
}

export type CompanyDb = Awaited<ReturnType<typeof openCompany>>;
