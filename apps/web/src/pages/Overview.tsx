import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router";

import { Card } from "../components/Card";
import { PaceBar } from "../components/charts";
import { PageHeader } from "../components/Layout";
import { MetricCard } from "../components/MetricCard";
import { SectionRule } from "../components/SectionRule";
import { useShell } from "../components/shell";
import { WorksWith } from "../components/WorksWith";
import { StatusBadge } from "../components/StatusBadge";
import { useDataSource } from "../data/context";
import { useMetricDefs, useSnapshot } from "../data/hooks";
import type { Insight } from "../data/types";
import { formatMetric } from "../lib/format";

/** A pixel block in the Amplify palette beside a card's label, coloured by the card's meaning. */
const PIXEL: Record<string, string> = { bad: "bg-bad", caution: "bg-caution yellow-edge", warn: "bg-warn", good: "bg-good", info: "bg-info" };

/** One insight card from the latest pipeline run (design §8, task 4.5): the headline and its
 * number, the trend from the weekly review, and a suggested next step. */
function InsightCard({ org, card }: { org: string; card: Insight }) {
  const { openDrill } = useShell();
  return (
    <article aria-label={card.title} className="flex flex-col gap-2 rounded-card border border-line bg-surface p-4">
      <div className="flex items-center justify-between gap-2">
        <h3 className="label flex items-center gap-2 text-ink-3">
          <span aria-hidden="true" className={`px h-2 w-2 rounded-[2px] ${PIXEL[card.tone] ?? "bg-data"}`} />
          {card.title}
        </h3>
        <StatusBadge tone={card.tone}>{card.status}</StatusBadge>
      </div>
      <p className="font-display text-lg font-semibold leading-snug">{card.headline}</p>
      {card.trend && <p className="text-sm text-ink-3">{card.trend}</p>}
      <p className="text-sm text-ink-2">
        <span className="font-semibold text-ink">Next step: </span>
        {card.next_step}
      </p>
      <div className="mt-auto flex flex-wrap gap-3 pt-1 text-sm">
        <Link to={`/${org}/${card.screen}`} className="text-frontend-ink hover:underline">
          Open {card.screen === "review" ? "the weekly review" : card.screen}
        </Link>
        {card.metric && (
          <button type="button" className="text-frontend-ink hover:underline" onClick={() => openDrill({ title: card.title, metricId: card.metric! })}>
            Show the records
          </button>
        )}
      </div>
    </article>
  );
}

function InsightCards({ org }: { org: string }) {
  const source = useDataSource();
  const insights = useQuery({ queryKey: ["insights", org], queryFn: () => source.insights(org), staleTime: Infinity });
  if (insights.isPending) return <div className="h-32 animate-pulse rounded-card bg-surface-2" />;
  if (insights.isError) return <p className="text-sm text-ink-2">The insight cards could not be loaded.</p>;
  // The pace card is the gauge above; the rest are the things that need someone this week.
  const cards = insights.data.cards.filter((c) => c.id !== "pace");
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {cards.map((c) => (
        <InsightCard key={c.id} org={org} card={c} />
      ))}
    </div>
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
                <span aria-hidden="true" className={`tint h-2.5 w-2.5 rounded-sm ${onPace ? "text-good" : "text-bad"}`} />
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

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-px overflow-hidden rounded-card border border-line bg-line">
        <MetricCard id="won_revenue_qtd" />
        <MetricCard id="weighted_forecast" />
        <MetricCard id="revenue_goal" note="Demo goal: set about 15% above where the quarter is heading" />
        <MetricCard id="goal_gap" />
      </div>

      <SectionRule>Needs you this week</SectionRule>
      <InsightCards org={org} />
      <p className="text-sm text-ink-3">Hours saved by agents arrive in Phase 5.</p>
      <WorksWith />
    </>
  );
}
