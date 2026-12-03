import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useParams } from "react-router";

import { Card } from "../components/Card";
import { PageHeader } from "../components/Layout";
import { useDataSource } from "../data/context";
import { formatMinutes } from "../lib/format";
import type { AgentInfo, AgentsView } from "../data/types";
import { useAgents } from "./Approvals";

const AUTONOMY: Record<AgentInfo["autonomy"], string> = {
  suggest: "Reports only",
  act_with_approval: "Asks before acting",
  act_automatically: "Acts on low-risk items",
};

function runLine(a: AgentInfo): string {
  const r = a.latest_run;
  if (!r) return "Has not run yet.";
  if (r.outcome === "off") return "Switched off.";
  const how =
    r.outcome === "model"
      ? "Written with the model"
      : "From its rules, no model";
  const made =
    a.autonomy === "suggest"
      ? ""
      : ` ${r.proposals} proposal${r.proposals === 1 ? "" : "s"}.`;
  return `${how}${r.reason ? ` (${r.reason})` : ""}.${made}`;
}

function approvedLine(n: number): string {
  return n === 0
    ? "nothing approved yet"
    : `from ${n} approved item${n === 1 ? "" : "s"}`;
}

/** The agent library (build plan 5.9, 5.10, design 9.1): what each agent does, when it runs,
 * how much it may do on its own, its latest run, and the time it has saved. */
export function Agents() {
  const { org = "" } = useParams();
  const view = useAgents(org);
  const source = useDataSource();
  const client = useQueryClient();
  const toggle = useMutation({
    mutationFn: ({ id, on }: { id: string; on: boolean }) =>
      source.setAgent(org, id, on),
    onSuccess: (next: AgentsView) => client.setQueryData(["agents", org], next),
  });
  const v = view.data;

  return (
    <>
      <PageHeader
        title="Agents"
        description="Each agent drafts work for a person to approve. Numbers come from rules; agents only write."
      />
      {view.isPending && (
        <div className="h-24 animate-pulse rounded-card bg-surface-2" />
      )}
      {view.isError && (
        <p className="text-sm text-ink-2">The agents could not be loaded.</p>
      )}
      {v && (
        <>
          <Card title="Time saved">
            <p className="flex items-baseline gap-1.5">
              <span
                className="num text-4xl font-bold"
                data-testid="hours-saved"
              >
                {formatMinutes(v.hours_saved.total_minutes)}
              </span>
              <span className="text-ink-2">
                {approvedLine(
                  Object.values(v.hours_saved.by_agent).reduce(
                    (n, r) => n + r.items,
                    0,
                  ),
                )}
              </span>
            </p>
            <p className="mt-1 text-sm text-ink-3">
              Each approved item counts the minutes its agent is set to save.
              Waiting: {v.pending.length} item
              {v.pending.length === 1 ? "" : "s"}, worth{" "}
              {formatMinutes(
                v.pending.reduce((n, a) => n + a.minutes_saved, 0),
              )}
              .
            </p>
          </Card>
          <Card title="Library">
            <p className="text-sm text-ink-3">
              Only the owner can switch an agent on or off. A switched-off agent
              skips its next runs; what it already proposed stays in Approvals.
            </p>
            {toggle.isError && (
              <p className="mt-2 text-sm text-ink-2" role="alert">
                {(toggle.error as Error).message}
              </p>
            )}
            <ul aria-label="Agents" className="divide-y divide-line">
              {v.agents.map((a) => (
                <li
                  key={a.id}
                  className="flex flex-col gap-1.5 py-4"
                  data-testid="agent"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{a.name}</span>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={a.enabled}
                      aria-label={`${a.name}: ${a.enabled ? "on" : "off"}`}
                      disabled={toggle.isPending}
                      onClick={() =>
                        toggle.mutate({ id: a.id, on: !a.enabled })
                      }
                      className={`inline-flex min-h-11 min-w-16 items-center justify-center gap-2 rounded-full border px-3 text-sm font-medium disabled:opacity-50 ${
                        a.enabled
                          ? "border-ink bg-ink text-surface"
                          : "border-line text-ink-2"
                      }`}
                    >
                      <span
                        aria-hidden="true"
                        className={`size-2 rounded-full ${a.enabled ? "bg-surface" : "bg-ink-3"}`}
                      />
                      {a.enabled ? "On" : "Off"}
                    </button>
                    <span className="text-sm text-ink-3">
                      {a.persona} · {AUTONOMY[a.autonomy]} ·{" "}
                      {a.mode === "rules"
                        ? "rules only"
                        : `${a.model_tier} model`}
                    </span>
                  </div>
                  <p className="text-sm text-ink-2">{a.purpose}</p>
                  <p className="text-sm text-ink-3">
                    Runs: {a.trigger}. Saves about {a.minutes_saved_per_action}{" "}
                    min per approved item.
                  </p>
                  <p className="text-sm">{runLine(a)}</p>
                  {a.id === "briefing" && a.latest_run?.text && (
                    <p className="rounded-md border border-line bg-surface-2 px-3 py-2 text-sm">
                      {a.latest_run.text}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          </Card>
        </>
      )}
    </>
  );
}
