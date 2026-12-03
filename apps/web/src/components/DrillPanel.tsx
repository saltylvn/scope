import { useParams } from "react-router";

import { useMetricDefs, useSql } from "../data/hooks";
import { DataTable } from "./DataTable";
import { useShell } from "./shell";

/** The console's split panel: the records behind whatever number was clicked. */
export function DrillPanel() {
  const { org = "" } = useParams();
  const { drill, closeDrill } = useShell();
  const defs = useMetricDefs();
  const sql = !drill ? null : "sql" in drill ? drill.sql : (defs.data?.get(drill.metricId)?.records ?? null);
  const result = useSql(org, sql);
  if (!drill) return null;

  return (
    <section
      aria-label="Records"
      className="max-h-[60dvh] md:max-h-[45vh] shrink-0 overflow-y-auto border-t-2 border-brand-border bg-surface px-4 py-4 sm:px-6"
    >
      <header className="mb-3 flex items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold">{drill.title}: records</h2>
          {drill.description && <p className="text-sm text-ink-2">{drill.description}</p>}
        </div>
        <button
          type="button"
          onClick={closeDrill}
          className="rounded-full border border-line px-3 py-1 text-sm hover:border-line-strong"
          aria-label="Close records"
        >
          Close
        </button>
      </header>
      {result.isPending && <p className="text-sm text-ink-2">Loading the in-browser database…</p>}
      {result.isError && <p className="text-sm text-bad-ink">Could not load records: {String(result.error)}</p>}
      {result.data && <DataTable rows={result.data} label={`${drill.title} records`} />}
    </section>
  );
}
