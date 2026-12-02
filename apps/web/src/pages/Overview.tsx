import { Link, useParams } from "react-router";

import { Card } from "../components/Card";
import { PaceBar } from "../components/charts";
import { PageHeader } from "../components/Layout";
import { MetricCard } from "../components/MetricCard";
import { SectionRule } from "../components/SectionRule";
import { useShell } from "../components/shell";
import { StatusBadge } from "../components/StatusBadge";
import { useMetricDefs, useSnapshot } from "../data/hooks";
import { formatMetric } from "../lib/format";

function Insight({ to, title, headline, tone, status }: { to: string; title: string; headline: string; tone: "good" | "bad" | "warn" | "caution"; status: string }) {
  return (
    <Link to={to} className="flex flex-col gap-2 rounded-card border border-line bg-surface p-4 hover:border-brand-border">
      <span className="text-sm text-ink-2">{title}</span>
      <span className="font-display text-lg font-semibold leading-snug">{headline}</span>
      <StatusBadge tone={tone}>{status}</StatusBadge>
    </Link>
  );
}

export function Overview() {
  const { org = "" } = useParams();
  const snapshot = useSnapshot(org);
  const defs = useMetricDefs();
  const { openDrill } = useShell();
  const m = snapshot.data?.metrics ?? {};
  const v = (id: string) => m[id] ?? 0;
  const usd = (n: number) => formatMetric("usd", n, true);
  const onPace = v("pace") >= 1;

  return (
    <>
      <PageHeader title="Overview" description="Where the quarter is heading, and the few things that need you this week." />
      <Card
        title="Pace against this quarter's goal"
        actions={<StatusBadge tone={onPace ? "good" : "bad"}>{onPace ? "On pace" : "Behind pace"}</StatusBadge>}
      >
        {snapshot.data && defs.data ? (
          <div className="flex flex-col gap-4">
            <p className="text-ink-2">
              Won <strong className="num text-ink">{usd(v("won_revenue_qtd"))}</strong> so far, with{" "}
              <strong className="num text-ink">{usd(v("weighted_forecast"))}</strong> more likely from open deals due this
              quarter. That is <strong className="num text-ink">{formatMetric("percent", v("pace"))}</strong> of the{" "}
              {usd(v("revenue_goal"))} goal
              {v("goal_gap") > 0 ? (
                <>
                  , a gap of <strong className="num text-ink">{usd(v("goal_gap"))}</strong>.
                </>
              ) : (
                "."
              )}
            </p>
            <PaceBar won={v("won_revenue_qtd")} forecast={v("weighted_forecast")} goal={v("revenue_goal")} format={usd} />
            <ul className="label flex flex-wrap gap-4 text-ink-2">
              <li className="flex items-center gap-1.5">
                <span aria-hidden="true" className={`h-2.5 w-2.5 rounded-sm ${onPace ? "bg-good" : "bg-bad"}`} />
                Won
              </li>
              <li className="flex items-center gap-1.5">
                <span aria-hidden="true" className={`hatch h-2.5 w-2.5 rounded-sm ${onPace ? "text-good" : "text-bad"}`} />
                Likely this quarter
              </li>
              <li className="flex items-center gap-1.5">
                <span aria-hidden="true" className="h-2.5 w-0 border-l-2 border-dashed border-ink-3" />
                Goal {usd(v("revenue_goal"))}
              </li>
            </ul>
            <div className="flex flex-wrap gap-3 text-sm">
              <button type="button" className="text-frontend-ink hover:underline" onClick={() => openDrill({ title: "Won this quarter", metricId: "won_revenue_qtd" })}>
                Deals won this quarter
              </button>
              <button type="button" className="text-frontend-ink hover:underline" onClick={() => openDrill({ title: "Weighted forecast", metricId: "weighted_forecast" })}>
                Deals in the forecast
              </button>
            </div>
          </div>
        ) : (
          <div className="h-24 animate-pulse rounded bg-surface-2" />
        )}
      </Card>

      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <MetricCard id="won_revenue_qtd" />
        <MetricCard id="weighted_forecast" />
        <MetricCard id="revenue_goal" note="Demo goal: set about 15% above where the quarter is heading" />
        <MetricCard id="goal_gap" />
      </div>

      <SectionRule>Needs you this week</SectionRule>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Insight
          to={`/${org}/pipeline`}
          title="Pipeline hygiene"
          headline={`${formatMetric("count", v("stale_deals"))} stale deals, ${formatMetric("count", v("past_due_deals"))} past due`}
          tone={v("stale_deals") + v("past_due_deals") > 0 ? "caution" : "good"}
          status={v("stale_deals") + v("past_due_deals") > 0 ? "Clean up" : "Clean"}
        />
        <Insight
          to={`/${org}/leads`}
          title="Speed to lead"
          headline={`Median first reply ${formatMetric("minutes", v("median_response_minutes"))}, ${formatMetric("count", v("waiting_leads"))} waiting`}
          tone={v("waiting_leads") > 0 ? "warn" : "good"}
          status={v("waiting_leads") > 0 ? "Leads waiting" : "No one waiting"}
        />
        <Insight
          to={`/${org}/clients`}
          title="Client health"
          headline={`${formatMetric("count", v("clients_at_risk"))} at risk, ${formatMetric("count", v("clients_to_watch"))} to watch`}
          tone={v("clients_at_risk") > 0 ? "bad" : "good"}
          status={v("clients_at_risk") > 0 ? "At risk" : "Healthy"}
        />
      </div>
      <p className="text-sm text-ink-3">
        The weekly business review arrives in Phase 4, and hours saved by agents in Phase 5.
      </p>
    </>
  );
}
