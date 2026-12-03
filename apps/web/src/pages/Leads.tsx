import { useParams } from "react-router";

import { Card } from "../components/Card";
import { DataTable } from "../components/DataTable";
import { PageHeader } from "../components/Layout";
import { MetricCard } from "../components/MetricCard";
import { StatusBadge } from "../components/StatusBadge";
import { useOrgMeta, useSql } from "../data/hooks";
import { formatBusinessHours, formatMinutes } from "../lib/format";

const STATUS = {
  in_target: { tone: "good", label: "In target" },
  slow: { tone: "caution", label: "Slow" },
  waiting: { tone: "warn", label: "Waiting" },
} as const;

export function Leads() {
  const { org = "" } = useParams();
  const meta = useOrgMeta(org).data;
  const leads = useSql(
    org,
    `SELECT l.id, l.company_name, l.source, l.created_at, l.business_response_minutes, l.response_minutes,
            l.business_minutes_open, l.is_overdue, l.status
     FROM leads l, meta m WHERE l.created_at >= m.now_ts - INTERVAL 30 DAY
     ORDER BY CASE l.status WHEN 'waiting' THEN 0 WHEN 'slow' THEN 1 ELSE 2 END, l.created_at DESC`,
  );
  const target = meta
    ? `Target: a first reply within ${formatMinutes(meta.lead_target_minutes)} of business time (${formatBusinessHours(meta.business_days, meta.day_start_minute, meta.day_end_minute)}, ${meta.time_zone}).`
    : "";
  return (
    <>
      <PageHeader title="Leads" description={`How fast new leads hear back, and who is still waiting. ${target}`} />
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-px overflow-hidden rounded-card border border-line bg-line">
        <MetricCard id="median_response_minutes" note="Business hours only" />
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
                key: "business_response_minutes",
                label: "First reply (business time)",
                render: (r) =>
                  r.business_response_minutes === null
                    ? `${formatMinutes(Number(r.business_minutes_open))} and counting`
                    : formatMinutes(Number(r.business_response_minutes)),
              },
              {
                key: "status",
                render: (r) => {
                  if (r.status === "waiting" && r.is_overdue) return <StatusBadge tone="bad">Overdue</StatusBadge>;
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
