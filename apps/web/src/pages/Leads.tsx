import { useParams } from "react-router";

import { Card } from "../components/Card";
import { DataTable } from "../components/DataTable";
import { PageHeader } from "../components/Layout";
import { MetricCard } from "../components/MetricCard";
import { StatusBadge } from "../components/StatusBadge";
import { useSql } from "../data/hooks";
import { formatMinutes } from "../lib/format";

const STATUS = {
  in_target: { tone: "good", label: "Within an hour" },
  slow: { tone: "caution", label: "Slow" },
  waiting: { tone: "warn", label: "Waiting" },
} as const;

export function Leads() {
  const { org = "" } = useParams();
  const leads = useSql(
    org,
    `SELECT l.id, l.company_name, l.source, l.created_at, l.response_minutes, l.hours_open, l.status
     FROM leads l, meta m WHERE l.created_at >= m.now_ts - INTERVAL 30 DAY
     ORDER BY CASE l.status WHEN 'waiting' THEN 0 WHEN 'slow' THEN 1 ELSE 2 END, l.created_at DESC`,
  );
  return (
    <>
      <PageHeader title="Leads" description="How fast new leads hear back, and who is still waiting. Target: a first reply within an hour." />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4">
        <MetricCard id="median_response_minutes" />
        <MetricCard id="leads_in_target" />
        <MetricCard id="waiting_leads" />
      </div>
      <Card title="Leads from the last 30 days">
        {leads.data ? (
          <DataTable
            label="Leads"
            rows={leads.data}
            columns={[
              { key: "company_name", label: "Lead" },
              { key: "source" },
              { key: "created_at", label: "Arrived" },
              {
                key: "response_minutes",
                label: "First reply",
                render: (r) => (r.response_minutes === null ? `${r.hours_open} h and counting` : formatMinutes(Number(r.response_minutes))),
              },
              {
                key: "status",
                render: (r) => {
                  const s = STATUS[r.status as keyof typeof STATUS];
                  return s ? <StatusBadge tone={s.tone}>{s.label}</StatusBadge> : String(r.status);
                },
              },
            ]}
          />
        ) : (
          <p className="text-sm text-ink-2">Loading the in-browser database…</p>
        )}
      </Card>
    </>
  );
}
