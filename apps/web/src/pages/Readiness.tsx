import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";

import { Card } from "../components/Card";
import { PageHeader } from "../components/Layout";
import { StatusBadge } from "../components/StatusBadge";
import { useDataSource } from "../data/context";
import type { ReadinessArea } from "../data/types";

/** One area's score as a thin bar against the threshold (dataviz: one hue, the number in text). */
function AreaRow({ area, threshold }: { area: ReadinessArea; threshold: number }) {
  const ready = area.score >= threshold;
  return (
    <li className="flex flex-col gap-1.5 border-b border-line py-3 last:border-0">
      <div className="flex items-baseline justify-between gap-3">
        <span className="font-medium">{area.label}</span>
        <span className="flex items-baseline gap-3">
          <span className="num text-lg font-semibold">{area.score}</span>
          <StatusBadge tone={ready ? "good" : "caution"}>{area.status}</StatusBadge>
        </span>
      </div>
      <div aria-hidden="true" className="relative h-2 rounded-full bg-surface-2">
        <div className="h-2 rounded-full bg-brand-solid" style={{ width: `${area.score}%` }} />
        <div className="absolute -top-1 h-4 w-0.5 bg-ink-3" style={{ left: `${threshold}%` }} />
      </div>
      {area.holding_down && <p className="text-sm text-ink-2">Holding it down: {area.holding_down}.</p>}
    </li>
  );
}

/** The AI readiness check (design §13, task 4.6): five areas scored in SQL, the three fixes that
 * matter most, and which agents are safe to switch on now. Every score opens to its checks. */
export function Readiness() {
  const { org = "" } = useParams();
  const source = useDataSource();
  const report = useQuery({ queryKey: ["readiness", org], queryFn: () => source.readiness(org), staleTime: Infinity });
  const r = report.data;

  return (
    <>
      <PageHeader
        title="AI readiness"
        description="Whether the CRM data is in good enough shape for agents to act on, and what to fix first."
      />
      {report.isPending && <div className="h-24 animate-pulse rounded-card bg-surface-2" />}
      {report.isError && <p className="text-sm text-ink-2">The readiness check could not be loaded.</p>}
      {r && (
        <>
          <Card
            title="Readiness score"
            actions={<StatusBadge tone={r.status === "Ready" ? "good" : "caution"}>{r.status}</StatusBadge>}
          >
            <p className="flex items-baseline gap-1.5">
              <span className="num text-4xl font-bold" data-testid="readiness-score">
                {r.score}
              </span>
              <span className="text-ink-2">of 100</span>
            </p>
            <p className="mt-1 text-sm text-ink-2">{r.summary}</p>
            <ul aria-label="Areas" className="mt-3">
              {r.areas.map((a) => (
                <AreaRow key={a.id} area={a} threshold={r.threshold} />
              ))}
            </ul>
            <p className="mt-2 text-sm text-ink-3">
              The mark on each bar is {r.threshold}: an area below it holds back the agents that rely on it.
            </p>
          </Card>

          {r.fixes.length > 0 && (
            <Card title="The fixes that matter most">
              <ol aria-label="Fixes" className="list-decimal space-y-2 pl-5">
                {r.fixes.map((f) => (
                  <li key={f.check}>{f.fix}</li>
                ))}
              </ol>
            </Card>
          )}

          <Card title="Agents you can switch on">
            <ul aria-label="Agents" className="divide-y divide-line">
              {r.agents.map((a) => (
                <li key={a.id} className="flex flex-col gap-1 py-3 sm:flex-row sm:items-start sm:gap-4">
                  <span className="shrink-0 sm:w-24">
                    <StatusBadge tone={a.ready ? "good" : "caution"}>{a.ready ? "Ready" : "Not yet"}</StatusBadge>
                  </span>
                  <span className="flex flex-col gap-0.5">
                    <span className="font-medium">{a.name}</span>
                    <span className="text-sm text-ink-2">{a.does}</span>
                    <span className="text-sm text-ink-3">{a.why}</span>
                  </span>
                </li>
              ))}
            </ul>
            <p className="mt-2 text-sm text-ink-3">Switch agents on or off on the Agents screen. Each one asks for approval before it changes anything.</p>
          </Card>

          <Card title="Every check">
            <div className="overflow-x-auto">
              <table aria-label="Every check" className="w-full text-left text-sm">
                <thead className="label text-ink-3">
                  <tr>
                    <th className="py-2 pr-4 font-normal">Check</th>
                    <th className="py-2 pr-4 font-normal">Area</th>
                    <th className="py-2 text-right font-normal">Points</th>
                  </tr>
                </thead>
                <tbody>
                  {r.areas.flatMap((a) =>
                    a.checks.map((c) => (
                      <tr key={c.id} className="border-t border-line">
                        <th scope="row" className="py-2 pr-4 font-normal text-ink">
                          {c.label}
                        </th>
                        <td className="py-2 pr-4 text-ink-2">{a.label}</td>
                        <td className="num py-2 text-right">{c.points}</td>
                      </tr>
                    )),
                  )}
                </tbody>
              </table>
            </div>
            <p className="mt-2 text-sm text-ink-3">
              A check scores 100 when 98% of its records pass and 0 when 60% or fewer do. Agents learn from every
              record, so 85% complete is not 85% ready.
            </p>
          </Card>
        </>
      )}
    </>
  );
}
