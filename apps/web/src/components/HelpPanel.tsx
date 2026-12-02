import { useMetricDefs } from "../data/hooks";
import { useShell } from "./shell";

/** The console's help panel: what a number means and the exact SQL that computes it. */
export function HelpPanel() {
  const { help, closeHelp } = useShell();
  const defs = useMetricDefs();
  if (!help) return null;
  const def = defs.data?.get(help);

  return (
    <aside aria-label="Help" className="fixed inset-0 z-20 overflow-y-auto bg-surface p-5 md:static md:z-auto md:w-80 md:shrink-0 md:border-l md:border-line">
      <header className="mb-3 flex items-start justify-between gap-2">
        <h2 className="text-lg font-semibold">{def?.label ?? help}</h2>
        <button type="button" onClick={closeHelp} className="text-sm text-ink-2 hover:text-ink" aria-label="Close help">
          ✕
        </button>
      </header>
      {def && (
        <div className="flex flex-col gap-4 text-sm">
          <p>{def.description}</p>
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-ink-2">
            <dt>Unit</dt>
            <dd>{def.unit}</dd>
            <dt>Period</dt>
            <dd>{def.grain}</dd>
          </dl>
          <div>
            <h3 className="label mb-1 text-ink-3">How it is calculated</h3>
            <pre className="num overflow-x-auto rounded-lg bg-surface-2 p-3 text-xs whitespace-pre-wrap text-backend-ink">
              {def.sql}
            </pre>
          </div>
          <p className="text-xs text-ink-3">
            One definition in <code>data/metrics.yaml</code> drives this number everywhere: the screens, the tests, and
            (later) the agents.
          </p>
        </div>
      )}
    </aside>
  );
}
