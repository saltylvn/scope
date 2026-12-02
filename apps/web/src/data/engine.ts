import type { Table } from "apache-arrow";

import { rows } from "./normalize";
import type { Row } from "./types";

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
  await conn.query(`SET search_path = '"${org}"'`);
  return {
    async query(sql: string): Promise<Row[]> {
      return rows(await conn.query(sql));
    },
  };
}

export type CompanyDb = Awaited<ReturnType<typeof openCompany>>;
