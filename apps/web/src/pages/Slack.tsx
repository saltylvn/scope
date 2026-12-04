import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";

import { PageHeader } from "../components/Layout";
import { Mrkdwn } from "../components/Mrkdwn";
import { useDataSource } from "../data/context";
import type { SlackBlock, SlackMessage, SlackView } from "../data/types";

/** Agent personas (scope_slack/worker.py) drawn as small coloured tiles, Scope's own palette. */
const TILE: Record<string, string> = {
  "Scope Analyst": "bg-brand-soft text-brand",
  "Scope Approvals": "bg-[#E8F0FD] text-[#2F5FB3]",
  "Scope Briefing": "bg-[#FFFBD0] text-ink",
  "Scope Pipeline": "bg-surface-2 text-ink-2",
};

const initials = (name: string) =>
  name
    .replace(/^Scope /, "")
    .split(/\s+/)
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

function Blocks({ blocks }: { blocks: SlackBlock[] }) {
  return (
    <div className="flex flex-col gap-1.5">
      {blocks.map((b, i) => {
        if (b.type === "section") return <div key={i}><Mrkdwn text={b.text.text} /></div>;
        if (b.type === "context")
          return (
            <div key={i} className="text-xs text-ink-3">
              {b.elements.map((e, j) => (
                <Mrkdwn key={j} text={e.text} />
              ))}
            </div>
          );
        return (
          <div key={i} className="flex flex-wrap gap-2 pt-1">
            {b.elements.map((e) => (
              <button
                key={e.action_id}
                type="button"
                disabled
                title="In a real workspace this decides the action. In the demo, use Approvals."
                className={`min-h-9 rounded-lg border px-3 text-sm font-semibold ${
                  e.style === "primary" ? "border-brand-border bg-brand-soft text-brand" : "border-line text-ink-2"
                } cursor-not-allowed`}
              >
                {e.text.text}
              </button>
            ))}
          </div>
        );
      })}
    </div>
  );
}

function Message({ m, view, reply = false }: { m: SlackMessage; view: SlackView; reply?: boolean }) {
  const time = new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
    timeZone: view.time_zone,
  }).format(new Date(Number(m.ts) * 1000));
  return (
    <li className={`flex gap-3 ${reply ? "" : "py-3"}`}>
      <span
        aria-hidden
        className={`mt-0.5 grid size-9 shrink-0 place-items-center rounded-lg font-display text-xs font-bold ${
          m.person ? "bg-ink text-surface" : (TILE[m.persona] ?? "bg-surface-2 text-ink-2")
        }`}
      >
        {m.person ? "SL" : initials(m.persona)}
      </span>
      <div className="min-w-0 flex-1 text-[15px] leading-relaxed">
        <p className="flex flex-wrap items-baseline gap-x-2">
          <span className="font-semibold">{m.persona}</span>
          {!m.person && <span className="tag">App</span>}
          <span className="text-xs text-ink-3">{time}</span>
          {m.edited && <span className="text-xs text-ink-3">(edited)</span>}
        </p>
        {m.blocks.length ? <Blocks blocks={m.blocks} /> : <Mrkdwn text={m.text} />}
        {m.thread && m.thread.length > 0 && (
          <ol
            className="mt-3 flex flex-col gap-3 border-l-2 border-line pl-4"
            aria-label={`Thread: ${m.thread.length} ${m.thread.length === 1 ? "reply" : "replies"}`}
          >
            {m.thread.map((r) => (
              <Message key={r.ts} m={r} view={view} reply />
            ))}
          </ol>
        )}
      </div>
    </li>
  );
}

/** The demo's Slack channel (build plan 7.8): what Scope's Slack app sent for this company,
 * recorded by the real worker instead of sent, then drawn here. */
export function Slack() {
  const { org = "" } = useParams();
  const source = useDataSource();
  const { data, isLoading, isError } = useQuery({ queryKey: ["slack", org], queryFn: () => source.slack(org) });

  return (
    <>
      <PageHeader
        title="Slack"
        description="Scope's agents post in your Slack under their own names: the overnight findings with Approve and Reject, the Monday review, lead alerts, and answers when you mention @Scope."
      />
      {isLoading && <p className="text-ink-2">Loading the channel…</p>}
      {isError && <p className="text-ink-2">The channel could not be loaded.</p>}
      {data === null && (
        <p className="text-ink-2">
          In your deployment, Scope posts in your own Slack workspace. Setup is in docs/runbooks/slack.md.
        </p>
      )}
      {data && (
        <section aria-label={`${data.channel}, as Scope posted to it`} className="rounded-card border border-line bg-surface">
          <header className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line px-4 py-3">
            <h2 className="font-display text-lg font-bold">{data.channel}</h2>
            <span className="text-xs text-ink-3">
              A day of posts on {data.as_of}; each runs on its own schedule
            </span>
          </header>
          <ol className="divide-y divide-line px-4">
            {data.messages.map((m) => (
              <Message key={m.ts} m={m} view={data} />
            ))}
          </ol>
        </section>
      )}
      {data && (
        <div className="flex flex-col gap-1 text-xs text-ink-3">
          <p>{data.note}</p>
          <p>
            Slack methods used: {data.methods.join(", ")}. Scope never reads channel history; chime-in is off until a
            channel turns it on.
          </p>
        </div>
      )}
    </>
  );
}
