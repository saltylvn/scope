import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";

import { Card } from "../components/Card";
import { PageHeader } from "../components/Layout";
import { StatusBadge, type Tone } from "../components/StatusBadge";
import { useDataSource } from "../data/context";
import { AccessDenied, type Run } from "../data/types";
import { formatDateTime } from "../lib/format";

const STEPS: Record<string, { label: string; what: string }> = {
  sync: { label: "Sync", what: "Copies records from the CRM into the lake" },
  transform: { label: "Transform", what: "Reshapes them into the common model and the marts" },
  metrics: { label: "Metrics", what: "Works out every number on the dashboards" },
  notify: { label: "Notify", what: "Sends the run summary" },
};
const ORDER = Object.keys(STEPS);
const STATUS: Record<Run["status"], { tone: Tone; label: string }> = {
  succeeded: { tone: "good", label: "Working" },
  running: { tone: "info", label: "Running" },
  failed: { tone: "bad", label: "Failed" },
};

function seconds(run: Run): string {
  const s = run.detail.seconds;
  return typeof s === "number" ? `${s < 1 ? "under 1" : Math.round(s)} s` : "—";
}

/** Settings (build plan 3.8): for now, system health, so a non-technical owner can see that the
 * nightly pipeline is running. Goals, people, and connectors join it in Phase 4. */
export function Settings() {
  const { org = "" } = useParams();
  const source = useDataSource();
  const health = useQuery({ queryKey: ["health", org], queryFn: () => source.health(org), retry: false });
  const latest = [...(health.data?.latest ?? [])].sort(
    (a, b) => ORDER.indexOf(a.component) - ORDER.indexOf(b.component),
  );
  const failed = latest.some((r) => r.status === "failed");

  return (
    <>
      <PageHeader title="Settings" description="Whether the data behind the dashboards is up to date." />
      <Card
        title="System health"
        actions={
          health.data &&
          (failed ? (
            <StatusBadge tone="bad">Needs attention</StatusBadge>
          ) : (
            <StatusBadge tone="good">All steps working</StatusBadge>
          ))
        }
      >
        {health.error instanceof AccessDenied ? (
          <p className="text-sm text-ink-2">Only the owner and leads can see system health.</p>
        ) : health.isError ? (
          <p className="text-sm text-bad-ink">System health could not be loaded.</p>
        ) : !health.data ? (
          <p className="text-sm text-ink-2">Loading…</p>
        ) : latest.length === 0 ? (
          <p className="text-sm text-ink-2">The pipeline has not run yet. It runs every night.</p>
        ) : (
          <div className="flex flex-col gap-3">
            <ul aria-label="Pipeline steps" className="divide-y divide-line">
              {latest.map((run) => {
                const step = STEPS[run.component] ?? { label: run.component, what: "" };
                const status = STATUS[run.status];
                return (
                  <li key={run.component} className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-0.5 py-2.5 sm:grid-cols-[10rem_1fr_auto_auto]">
                    <span className="font-medium">{step.label}</span>
                    <span className="col-start-1 text-sm text-ink-2 sm:col-start-2">{step.what}</span>
                    <span className="num col-start-1 text-sm text-ink-3 sm:col-start-3">
                      {formatDateTime(run.started_at)} · {seconds(run)}
                    </span>
                    <span className="col-start-2 row-start-1 justify-self-end sm:col-start-4">
                      <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                    </span>
                  </li>
                );
              })}
            </ul>
            {health.data.note && <p className="text-sm text-ink-3">{health.data.note}</p>}
          </div>
        )}
      </Card>
    </>
  );
}
