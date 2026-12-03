import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "react-router";

import { Card } from "../components/Card";
import { PageHeader } from "../components/Layout";
import { StatusBadge } from "../components/StatusBadge";
import { useDataSource } from "../data/context";
import type { AgentsView, Decision, ProposedAction } from "../data/types";

const KIND: Record<ProposedAction["kind"], string> = {
  create_task: "Task",
  draft_email: "Email draft",
  update_close_date: "Close date",
  notify_owner: "Heads-up",
};

export function useAgents(org: string) {
  const source = useDataSource();
  return useQuery({
    queryKey: ["agents", org],
    queryFn: () => source.agents(org),
  });
}

function ActionRow({
  action,
  agentName,
  onDecide,
  busy,
}: {
  action: ProposedAction;
  agentName: string;
  onDecide?: (d: Decision) => void;
  busy: boolean;
}) {
  return (
    <li className="flex flex-col gap-2 py-4" data-testid="action">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge tone="neutral">{KIND[action.kind]}</StatusBadge>
        <span className="font-medium">{action.title}</span>
      </div>
      <p className="rounded-md border border-line bg-surface-2 px-3 py-2 text-sm">
        {action.preview}
      </p>
      <p className="text-sm text-ink-2">
        Why: {action.reason}
        {/[.!?]$/.test(action.reason) ? "" : "."}{" "}
        <span className="text-ink-3">Proposed by {agentName}.</span>
      </p>
      {onDecide ? (
        <div className="flex gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={() => onDecide("approve")}
            className="min-h-11 rounded-full bg-ink px-5 text-sm font-medium text-surface disabled:opacity-50"
          >
            Approve
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => onDecide("reject")}
            className="min-h-11 rounded-full border border-line px-5 text-sm font-medium disabled:opacity-50"
          >
            Reject
          </button>
        </div>
      ) : (
        <p className="text-sm text-ink-3">
          {action.status === "approved" || action.status === "executed"
            ? "Approved"
            : "Rejected"}
          {action.decided_by ? ` by ${action.decided_by}` : ""}.
        </p>
      )}
    </li>
  );
}

/** The approval queue (build plan 5.5, design 9.3): every change an agent proposes waits here
 * for a person. Approve or reject is one button; each decision is recorded with who and when. */
export function Approvals() {
  const { org = "" } = useParams();
  const source = useDataSource();
  const client = useQueryClient();
  const view = useAgents(org);
  const decide = useMutation({
    mutationFn: ({ id, d }: { id: string; d: Decision }) =>
      source.decide(org, id, d),
    onSuccess: (next: AgentsView) => client.setQueryData(["agents", org], next),
  });
  const v = view.data;
  const names = Object.fromEntries(
    (v?.agents ?? []).map((a) => [a.id, a.name]),
  );

  return (
    <>
      <PageHeader
        title="Approvals"
        description="Changes the agents propose. Nothing reaches the CRM until a person approves it."
      />
      {view.isPending && (
        <div className="h-24 animate-pulse rounded-card bg-surface-2" />
      )}
      {view.isError && (
        <p className="text-sm text-ink-2">
          The approval queue could not be loaded.
        </p>
      )}
      {v && (
        <>
          <Card title={`Waiting for a decision (${v.pending.length})`}>
            {v.pending.length === 0 ? (
              <p className="text-sm text-ink-2">
                Nothing waiting. New proposals arrive after each agent run.
              </p>
            ) : (
              <ul aria-label="Waiting" className="divide-y divide-line">
                {v.pending.map((a) => (
                  <ActionRow
                    key={a.id}
                    action={a}
                    agentName={names[a.agent_id] ?? a.agent_id}
                    busy={decide.isPending}
                    onDecide={
                      v.can_decide
                        ? (d) => decide.mutate({ id: a.id, d })
                        : undefined
                    }
                  />
                ))}
              </ul>
            )}
            {decide.isError && (
              <p className="mt-2 text-sm text-ink-2">
                {(decide.error as Error).message}
              </p>
            )}
            {v.note && <p className="mt-2 text-sm text-ink-3">{v.note}</p>}
          </Card>
          {v.decided.length > 0 && (
            <Card title="Decided">
              <ul aria-label="Decided" className="divide-y divide-line">
                {v.decided.map((a) => (
                  <ActionRow
                    key={a.id}
                    action={a}
                    agentName={names[a.agent_id] ?? a.agent_id}
                    busy={false}
                  />
                ))}
              </ul>
            </Card>
          )}
        </>
      )}
    </>
  );
}
