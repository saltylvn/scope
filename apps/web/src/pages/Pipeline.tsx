import { useParams } from "react-router";

import { Card } from "../components/Card";
import { ChartFrame, ColumnChart, Legend, PairedBars } from "../components/charts";
import { DataTable } from "../components/DataTable";
import { PageHeader } from "../components/Layout";
import { MetricCard } from "../components/MetricCard";
import { StatusBadge } from "../components/StatusBadge";
import { useSql } from "../data/hooks";
import { formatDate, formatMetric } from "../lib/format";

const usd = (n: number) => formatMetric("usd", n, true);

export function Pipeline() {
  const { org = "" } = useParams();
  const stages = useSql(org, "SELECT stage, open_deals, open_amount, weighted_amount, win_rate, stale_deals, past_due_deals FROM pipeline_stages ORDER BY stage_order");
  const monthly = useSql(org, "SELECT month, won_deals, won_amount FROM monthly ORDER BY month");
  const open = useSql(
    org,
    `SELECT id, company_name, owner_name, stage, amount, close_date, days_since_touch, is_stale, is_past_due
     FROM deals WHERE status = 'open' ORDER BY is_stale DESC, is_past_due DESC, amount DESC`,
  );

  return (
    <>
      <PageHeader title="Pipeline" description="Open deals by stage, what the pipeline is likely to bring in, and the deals going quiet." />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-5">
        <MetricCard id="open_pipeline" />
        <MetricCard id="weighted_forecast" />
        <MetricCard id="win_rate" />
        <MetricCard id="stale_deals" />
        <MetricCard id="past_due_deals" />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          {stages.data ? (
            <ChartFrame
              title="Open pipeline by stage"
              subtitle="Full amount, and the part this stage usually wins"
              table={stages.data}
              legend={<Legend items={[{ label: "Open amount", swatch: "bg-info/30" }, { label: "Weighted by stage win rate", swatch: "bg-info" }]} />}
            >
              <PairedBars
                format={usd}
                rows={stages.data.map((s) => ({ label: String(s.stage).replace(/_/g, " "), total: Number(s.open_amount), part: Number(s.weighted_amount) }))}
              />
            </ChartFrame>
          ) : (
            <p className="text-sm text-ink-2">Loading the in-browser database…</p>
          )}
        </Card>
        <Card>
          {monthly.data ? (
            <ChartFrame title="Won revenue by month" subtitle="Last 24 months" table={monthly.data}>
              <ColumnChart
                format={usd}
                points={monthly.data.map((r) => ({ label: formatDate(String(r.month)).replace(/ \d+,/, ""), value: Number(r.won_amount) }))}
              />
            </ChartFrame>
          ) : (
            <p className="text-sm text-ink-2">Loading…</p>
          )}
        </Card>
      </div>
      <Card title="Open deals">
        {open.data ? (
          <DataTable
            label="Open deals"
            rows={open.data}
            columns={[
              { key: "company_name", label: "Company" },
              { key: "owner_name", label: "Owner" },
              { key: "stage" },
              { key: "amount" },
              { key: "close_date" },
              { key: "days_since_touch", label: "Days since touch" },
              {
                key: "is_stale",
                label: "Status",
                render: (r) =>
                  r.is_past_due ? (
                    <StatusBadge tone="bad">Past due</StatusBadge>
                  ) : r.is_stale ? (
                    <StatusBadge tone="caution">Stale</StatusBadge>
                  ) : (
                    <StatusBadge tone="good">Active</StatusBadge>
                  ),
              },
            ]}
          />
        ) : (
          <p className="text-sm text-ink-2">Loading…</p>
        )}
      </Card>
    </>
  );
}
