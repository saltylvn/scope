import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useParams } from "react-router";

import { Card } from "../components/Card";
import { PageHeader } from "../components/Layout";
import { StatusBadge, type Tone } from "../components/StatusBadge";
import { useDataSource } from "../data/context";
import { useSettings, useSnapshot } from "../data/hooks";
import { AccessDenied, type Run } from "../data/types";
import { formatBusinessHours, formatDateTime, formatMetric, formatMinutes } from "../lib/format";

const minutesOf = (clock: string) => {
  const [h, m] = clock.split(":").map(Number);
  return h! * 60 + m!;
};

/** This quarter's revenue goal (task 4.1). Saving it moves pace and the gap at once: the
 * browser reruns the goal metrics; the marts pick it up at the next nightly run. */
function GoalCard({ org }: { org: string }) {
  const source = useDataSource();
  const client = useQueryClient();
  const settings = useSettings(org);
  const snapshot = useSnapshot(org);
  const quarter = snapshot.data?.quarter;
  const current = settings.data?.goals.find((g) => g.period === quarter && g.metric === "won_revenue" && g.owner_id === null);
  const built = snapshot.data?.goals?.find((g) => g.period === quarter && g.metric === "won_revenue");
  const [draft, setDraft] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: (target: number) => source.saveGoal(org, { period: quarter!, metric: "won_revenue", target, owner_id: null }),
    onSuccess: async () => {
      setDraft(null);
      await client.invalidateQueries({ queryKey: ["settings", org] });
      await client.invalidateQueries({ queryKey: ["snapshot", org] });
    },
  });
  const value = draft ?? (current ? String(current.target) : "");
  const target = Number(value.replace(/[$,\s]/g, ""));
  const valid = Number.isFinite(target) && target > 0 && target <= 1e9;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (valid) save.mutate(target);
  };

  if (!quarter || !settings.data) return <Card title="Goals"><p className="text-sm text-ink-2">Loading…</p></Card>;
  const canEdit = settings.data.can_edit_goals;
  return (
    <Card title={`Revenue goal, ${quarter.replace("-", " ")}`}>
      <p className="text-sm text-ink-2">
        Revenue won this quarter, company-wide. Pace and the gap on Overview and Pipeline measure against it.
      </p>
      {canEdit ? (
        <form onSubmit={submit} className="mt-3 flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1 text-sm text-ink-2">
            Goal in US dollars
            <input
              inputMode="numeric"
              value={value}
              onChange={(e) => setDraft(e.target.value)}
              aria-invalid={!valid}
              className="num min-h-11 w-48 rounded-lg border border-line-strong bg-canvas px-3 text-base text-ink"
            />
          </label>
          <button
            type="submit"
            disabled={!valid || save.isPending || target === current?.target}
            className="min-h-11 rounded-full bg-brand-solid px-5 font-semibold text-on-brand hover:bg-brand-solid-hover disabled:opacity-40"
          >
            {save.isPending ? "Saving…" : "Save goal"}
          </button>
          {built && current && current.target !== built.target && (
            <button
              type="button"
              onClick={() => save.mutate(built.target)}
              className="min-h-11 rounded-full border border-line px-4 text-sm text-ink-2 hover:bg-surface-2"
            >
              Back to {formatMetric("usd", built.target, true)}
            </button>
          )}
        </form>
      ) : (
        <p className="num mt-2 text-lg font-semibold">{formatMetric("usd", current?.target ?? null)}</p>
      )}
      {!valid && canEdit && <p className="mt-1 text-sm text-bad-ink">Enter an amount above $0.</p>}
      {save.isError && (
        <p className="mt-1 text-sm text-bad-ink">
          {save.error instanceof AccessDenied ? "Only leads and the owner can change goals." : `Not saved: ${save.error.message}`}
        </p>
      )}
      {save.isSuccess && <p role="status" className="mt-1 text-sm text-good-ink">Saved. Pace and the gap now use this goal.</p>}
      {!canEdit && <p className="mt-1 text-sm text-ink-3">Only leads and the owner can change goals.</p>}
      {settings.data.note && <p className="mt-2 text-sm text-ink-3">{settings.data.note}</p>}
    </Card>
  );
}

/** How fast a lead should hear back, in business hours (task 4.3). */
function LeadResponseCard({ org }: { org: string }) {
  const settings = useSettings(org);
  const s = settings.data?.settings;
  if (!s) return null;
  const lr = s.lead_response;
  return (
    <Card title="Lead response">
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
        <dt className="text-ink-2">Target</dt>
        <dd>First reply within {formatMinutes(lr.target_minutes)} of business time</dd>
        <dt className="text-ink-2">Business hours</dt>
        <dd>{formatBusinessHours(lr.business_days, minutesOf(lr.day_start), minutesOf(lr.day_end))}</dd>
        <dt className="text-ink-2">Time zone</dt>
        <dd>{s.time_zone.replace(/_/g, " ")}</dd>
      </dl>
      <p className="mt-2 text-sm text-ink-3">
        {settings.data?.can_edit_settings
          ? "Changes apply at the next nightly run."
          : "Set by the owner. A change applies at the next nightly run."}
      </p>
    </Card>
  );
}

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

/** Settings (build plan 3.8, 4.1): goals, the lead response target, and system health, so a
 * non-technical owner can see that the nightly pipeline is running. */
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
      <PageHeader title="Settings" description="This quarter's goal, the lead response target, and whether the data is up to date." />
      <GoalCard org={org} />
      <LeadResponseCard org={org} />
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
