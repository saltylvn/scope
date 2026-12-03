import { useParams } from "react-router";

import { Card } from "../components/Card";
import { ChartFrame, ColumnChart, Legend, PairedBars } from "../components/charts";
import { DataTable } from "../components/DataTable";
import { PageHeader } from "../components/Layout";
import { MetricCard } from "../components/MetricCard";
import { StatusBadge } from "../components/StatusBadge";
import { useRecords, useSnapshot, useSql } from "../data/hooks";
import { formatDate, formatMetric } from "../lib/format";

const usd = (n: number) => formatMetric("usd", n, true);

/** Task 4.2: where the quarter is heading against the goal, and which deals would close the gap.
 * Every number is a metric from metrics.yaml; this only lines them up. */
function ForecastGap({ org }: { org: string }) {
  const snapshot = useSnapshot(org);
  const upside = useRecords(org, "forecast_upside");
  const m = snapshot.data?.metrics;
  if (!m) return <div className="h-24 animate-pulse rounded bg-surface-2" />;
  const won = m.won_revenue_qtd ?? 0;
  const likely = m.weighted_forecast ?? 0;
  const goal = m.revenue_goal ?? 0;
  const gap = m.goal_gap ?? 0;
  const totalUpside = m.forecast_upside ?? 0;
  const rows = upside.data ?? [];
  // The deals that close the gap: biggest upside first, until the running total covers it.
  const needed = rows.findIndex((r) => Number(r.cumulative_upside) >= gap);
  const closing = gap > 0 ? rows.slice(0, needed === -1 ? rows.length : needed + 1) : [];
  const step = (label: string, value: number, strong = false) => (
    <div className="flex flex-col">
      <span className="label text-ink-3">{label}</span>
      <span className={`num ${strong ? "text-xl font-semibold text-ink" : "text-lg text-ink-2"}`}>{usd(value)}</span>
    </div>
  );
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end gap-x-4 gap-y-2" aria-label="Forecast against goal">
        {step("Won", won)}
        <span className="text-ink-3">+</span>
        {step("Likely from open deals", likely)}
        <span className="text-ink-3">=</span>
        {step("Heading for", won + likely, true)}
        <span className="text-ink-3">of</span>
        {step("Goal", goal)}
        <span className="ml-auto">
          {gap > 0 ? <StatusBadge tone="bad">Gap {usd(gap)}</StatusBadge> : <StatusBadge tone="good">Goal covered</StatusBadge>}
        </span>
      </div>
      {gap > 0 && (
        <>
          <p className="text-sm text-ink-2">
            {totalUpside >= gap
              ? `Closing these ${closing.length} deals in full, biggest upside first, would cover the gap. Upside is what a deal adds beyond its weighted amount.`
              : `Even if every open deal due this quarter closed, the quarter would end ${usd(gap - totalUpside)} short. The gap needs new deals that can close by quarter end.`}
          </p>
          {upside.data ? (
            <DataTable
              label="Deals that close the gap"
              rows={closing}
              columns={[
                { key: "company_name", label: "Company" },
                { key: "owner_name", label: "Owner" },
                { key: "stage" },
                { key: "amount" },
                { key: "win_rate", label: "Stage win rate" },
                { key: "upside_amount", label: "Upside" },
                { key: "cumulative_upside", label: "Running total" },
                { key: "close_date" },
              ]}
            />
          ) : (
            <p className="text-sm text-ink-2">Loading…</p>
          )}
        </>
      )}
    </div>
  );
}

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
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-px overflow-hidden rounded-card border border-line bg-line">
        <MetricCard id="open_pipeline" />
        <MetricCard id="weighted_forecast" />
        <MetricCard id="win_rate" />
        <MetricCard id="stale_deals" />
        <MetricCard id="past_due_deals" />
      </div>
      <Card title="Forecast and gap">
        <ForecastGap org={org} />
      </Card>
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
