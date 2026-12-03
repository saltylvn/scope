import { useParams } from "react-router";

import { useMetric } from "../data/hooks";
import { formatMetric } from "../lib/format";
import { useShell } from "./shell";

/**
 * One number from the metric catalogue. The figure opens its records (build plan 2.4); "Info"
 * opens the definition and the SQL behind it.
 */
export function MetricCard({ id, note }: { id: string; note?: string }) {
  const { org = "" } = useParams();
  const { def, value, loading } = useMetric(org, id);
  const { openHelp, openDrill } = useShell();
  const text = def ? formatMetric(def.unit, value, true) : "—";
  const canDrill = Boolean(def?.records);

  return (
    <div className="flex flex-col gap-1 rounded-card border border-line bg-surface p-4">
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm text-ink-2">{def?.label ?? id}</span>
        <button
          type="button"
          className="text-xs font-semibold text-frontend-ink hover:underline"
          onClick={() => openHelp(id)}
          aria-label={`About ${def?.label ?? id}`}
        >
          Info
        </button>
      </div>
      {loading ? (
        <span className="num h-9 w-24 animate-pulse rounded bg-surface-2" aria-label="Loading" />
      ) : canDrill ? (
        <button
          type="button"
          className="num w-fit text-left text-2xl font-medium sm:text-3xl text-ink underline decoration-line-strong decoration-dotted underline-offset-4 hover:decoration-brand"
          onClick={() => openDrill({ title: def!.label, description: def!.description, metricId: id })}
          data-metric={id}
        >
          {text}
        </button>
      ) : (
        <span className="num text-2xl font-medium sm:text-3xl" data-metric={id}>
          {text}
        </span>
      )}
      {note && <span className="text-xs text-ink-3">{note}</span>}
    </div>
  );
}
