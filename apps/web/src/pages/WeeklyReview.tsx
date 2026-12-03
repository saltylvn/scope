import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router";

import { Card } from "../components/Card";
import { PageHeader } from "../components/Layout";
import { StatusBadge } from "../components/StatusBadge";
import { useDataSource } from "../data/context";
import type { Review, ReviewChange } from "../data/types";
import { formatDate, formatMetric } from "../lib/format";

const TONE_WORD = { good: "Better", bad: "Worse", neutral: "Steady" } as const;

function weekLabel(r: Review) {
  return `${formatDate(r.week_start).replace(/, \d{4}$/, "")} – ${formatDate(r.week_end)}`;
}

function TopChange({ change }: { change: ReviewChange }) {
  return (
    <li className="flex flex-col gap-1.5 border-b border-line py-3 last:border-0 sm:flex-row sm:items-start sm:gap-3">
      <span className="shrink-0">
        <StatusBadge tone={change.tone}>{TONE_WORD[change.tone]}</StatusBadge>
      </span>
      <span className="text-ink">{change.headline}</span>
    </li>
  );
}

/** Averages of counts keep one decimal (0.6 deals a week), unlike headline counts. */
function average(c: ReviewChange): string {
  if (c.unit === "count" && c.average !== null && !Number.isInteger(c.average)) return c.average.toFixed(1);
  return formatMetric(c.unit, c.average);
}

function vsAverage(c: ReviewChange): string {
  if (c.vs_average === null) return "—";
  if (Math.abs(c.vs_average) >= 10) return c.direction === "up" ? "far above" : "far below";
  const pct = Math.round(c.vs_average * 100);
  return `${pct > 0 ? "+" : ""}${pct}%`;
}

/** Weekly business review (design §8, task 4.7): rule-based comparisons of last week against the
 * week before and the 8-week average. The briefing agent writes the summary
 * (Phase 5) when a deployment has models on; its numbers are checked against this review. */
export function WeeklyReview() {
  const { org = "" } = useParams();
  const source = useDataSource();
  const reviews = useQuery({ queryKey: ["reviews", org], queryFn: () => source.reviews(org), staleTime: Infinity });
  const [picked, setPicked] = useState(0);
  const list = reviews.data ?? [];
  const review = list[Math.min(picked, Math.max(list.length - 1, 0))];

  return (
    <>
      <PageHeader
        title="Weekly review"
        description="What changed last week, measured against the week before and the eight weeks before that."
      />
      {reviews.isPending && <div className="h-24 animate-pulse rounded-card bg-surface-2" />}
      {reviews.isError && <p className="text-sm text-ink-2">The weekly review could not be loaded.</p>}
      {review && (
        <>
          <div role="group" aria-label="Week" className="flex flex-wrap gap-2">
            {list.map((r, i) => (
              <button
                key={r.week_start}
                type="button"
                aria-pressed={r === review}
                onClick={() => setPicked(i)}
                className={`rounded-full border px-3 py-1.5 text-sm ${
                  r === review ? "border-brand-border bg-brand-soft font-semibold text-brand" : "border-line text-ink-2 hover:bg-surface-2"
                }`}
              >
                {i === 0 ? `Last week · ${weekLabel(r)}` : weekLabel(r)}
              </button>
            ))}
          </div>
          <Card title={`Top changes, ${weekLabel(review)}`}>
            <p className="text-sm text-ink-2">{review.summary}</p>
            {review.top.length > 0 && (
              <ul aria-label="Top changes" className="mt-1">
                {review.top.map((c) => (
                  <TopChange key={c.measure} change={c} />
                ))}
              </ul>
            )}
            <p className="mt-3 text-sm text-ink-3">
              {review.narrative ?? "The Weekly briefing agent writes a short summary of these changes each Monday. Every number it writes must match a number on this page, or the plain review is shown instead."}
            </p>
          </Card>
          <Card title="Every measure">
            <div className="overflow-x-auto">
              <table aria-label="Every measure" className="w-full text-left text-sm">
                <thead className="label text-ink-3">
                  <tr>
                    <th className="py-2 pr-4 font-normal">Measure</th>
                    <th className="py-2 pr-4 text-right font-normal">This week</th>
                    <th className="py-2 pr-4 text-right font-normal">Week before</th>
                    <th className="py-2 pr-4 text-right font-normal">8-week average</th>
                    <th className="py-2 text-right font-normal">Against average</th>
                  </tr>
                </thead>
                <tbody>
                  {review.measures.map((c) => (
                    <tr key={c.measure} className="border-t border-line">
                      <th scope="row" className="py-2 pr-4 font-normal text-ink">
                        {c.label}
                      </th>
                      <td className="num py-2 pr-4 text-right">{formatMetric(c.unit, c.value)}</td>
                      <td className="num py-2 pr-4 text-right text-ink-2">{formatMetric(c.unit, c.previous)}</td>
                      <td className="num py-2 pr-4 text-right text-ink-2">{average(c)}</td>
                      <td className="num py-2 text-right">
                        <span className="sr-only">{TONE_WORD[c.tone]}: </span>
                        {vsAverage(c)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </>
  );
}
