/**
 * DuckDB-Wasm in a Web Worker, loaded only when a screen first needs SQL. The engine files are
 * served from Scope's own origin (Vite copies them into the build); nothing is fetched from a CDN.
 */
import ehWasm from "@duckdb/duckdb-wasm/dist/duckdb-eh.wasm?url";
import mvpWasm from "@duckdb/duckdb-wasm/dist/duckdb-mvp.wasm?url";
import ehWorker from "@duckdb/duckdb-wasm/dist/duckdb-browser-eh.worker.js?url";
import mvpWorker from "@duckdb/duckdb-wasm/dist/duckdb-browser-mvp.worker.js?url";

import { type ArrowConnection } from "./engine";

export async function connectDuckDb(): Promise<() => Promise<ArrowConnection>> {
  const duckdb = await import("@duckdb/duckdb-wasm");
  const bundle = await duckdb.selectBundle({
    mvp: { mainModule: mvpWasm, mainWorker: mvpWorker },
    eh: { mainModule: ehWasm, mainWorker: ehWorker },
  });
  if (!bundle.mainWorker) throw new Error("no DuckDB worker for this browser");
  const worker = new Worker(bundle.mainWorker);
  const db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), worker);
  await db.instantiate(bundle.mainModule);
  // The demo has no reason to reach other hosts; keep the engine from trying.
  const setup = await db.connect();
  await setup.query("SET autoinstall_known_extensions = false");
  await setup.query("SET autoload_known_extensions = false");
  await setup.close();
  return async () => (await db.connect()) as unknown as ArrowConnection;
}
