import { useParams } from "react-router";

import { Card } from "../components/Card";
import { DataTable } from "../components/DataTable";
import { PageHeader } from "../components/Layout";
import { MetricCard } from "../components/MetricCard";
import { StatusBadge } from "../components/StatusBadge";
import { useSql } from "../data/hooks";
import type { Value } from "../data/types";

const HEALTH = {
  red: { tone: "bad", label: "At risk" },
  yellow: { tone: "caution", label: "Watch" },
  green: { tone: "good", label: "Healthy" },
} as const;

function Health({ value }: { value: Value }) {
  const h = HEALTH[value as keyof typeof HEALTH];
  return h ? <StatusBadge tone={h.tone}>{h.label}</StatusBadge> : <>{String(value)}</>;
}

export function Clients() {
  const { org = "" } = useParams();
  const clients = useSql(
    org,
    `SELECT id, name, owner_name, health, days_since_two_way, next_renewal_date, renewal_amount, reasons
     FROM clients ORDER BY CASE health WHEN 'red' THEN 0 WHEN 'yellow' THEN 1 ELSE 2 END, days_since_two_way DESC`,
  );
  const renewals = useSql(
    org,
    `SELECT id, name, owner_name, next_renewal_date, days_to_renewal, renewal_amount, health
     FROM clients WHERE days_to_renewal BETWEEN 0 AND 90 ORDER BY days_to_renewal`,
  );
  return (
    <>
      <PageHeader title="Clients" description="Who has gone quiet, why, and which renewals are coming up." />
      <div className="grid grid-cols-2 gap-px overflow-hidden rounded-card border border-line bg-line">
        <MetricCard id="clients_at_risk" note="No reply or meeting in more than 45 days" />
        <MetricCard id="clients_to_watch" note="No reply or meeting in more than 21 days" />
      </div>
      <Card title="Client health">
        {clients.data ? (
          <DataTable
            label="Client health"
            rows={clients.data}
            columns={[
              { key: "name", label: "Client" },
              { key: "owner_name", label: "Owner" },
              { key: "health", render: (r) => <Health value={r.health ?? null} /> },
              { key: "days_since_two_way", label: "Days since two-way contact" },
              { key: "reasons", label: "Why" },
            ]}
          />
        ) : (
          <p className="text-sm text-ink-2">Loading the in-browser database…</p>
        )}
      </Card>
      <Card title="Renewals in the next 90 days">
        {renewals.data ? (
          <DataTable
            label="Renewals"
            rows={renewals.data}
            empty="No renewals in the next 90 days."
            columns={[
              { key: "name", label: "Client" },
              { key: "owner_name", label: "Owner" },
              { key: "next_renewal_date", label: "Renews" },
              { key: "days_to_renewal", label: "Days to go" },
              { key: "renewal_amount", label: "Amount" },
              { key: "health", render: (r) => <Health value={r.health ?? null} /> },
            ]}
          />
        ) : (
          <p className="text-sm text-ink-2">Loading…</p>
        )}
      </Card>
    </>
  );
}
