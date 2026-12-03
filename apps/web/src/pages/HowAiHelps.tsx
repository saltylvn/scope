import { type RefObject, useEffect, useRef, useState } from "react";
import { useParams } from "react-router";

import { FeedVisual, LoopVisual, MapVisual, feedEvents, loopSteps } from "../components/AiVisuals";
import { Card } from "../components/Card";
import { PageHeader } from "../components/Layout";
import { useCompanies } from "../data/hooks";
import { savePng } from "../lib/saveVisual";
import { useAgents } from "./Approvals";

function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(
    () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  useEffect(() => {
    if (typeof matchMedia !== "function") return;
    const q = matchMedia("(prefers-reduced-motion: reduce)");
    const on = () => setReduced(q.matches);
    q.addEventListener?.("change", on);
    return () => q.removeEventListener?.("change", on);
  }, []);
  return reduced;
}

/** Steps through 0..count-1 every `ms`, or stays at `still` when motion is reduced or paused. */
function useTicker(count: number, ms: number, run: boolean, still: number | null) {
  const [i, setI] = useState(0);
  useEffect(() => {
    if (!run || count === 0) return;
    const t = setInterval(() => setI((n) => (n + 1) % count), ms);
    return () => clearInterval(t);
  }, [count, ms, run]);
  return run ? i : still;
}

function SaveButton({ onSave, label }: { onSave: () => Promise<void>; label: string }) {
  const [state, setState] = useState<"idle" | "busy" | "error">("idle");
  return (
    <span className="flex items-center gap-2">
      {state === "error" && <span role="alert" className="text-xs text-ink-2">Could not save. Try again.</span>}
      <button
        type="button"
        aria-label={label}
        disabled={state === "busy"}
        onClick={async () => {
          setState("busy");
          try {
            await onSave();
            setState("idle");
          } catch {
            setState("error");
          }
        }}
        className="min-h-11 rounded-full border border-line bg-surface px-4 text-sm font-medium hover:bg-surface-2 disabled:opacity-50"
      >
        {state === "busy" ? "Saving…" : "Save image"}
      </button>
    </span>
  );
}

/** "How AI helps" (client demo screen): three pictures of how Scope's agents and AI work for this
 * business, each saveable as a 16:9 PNG slide. Built from the org's real agents and approvals. */
export function HowAiHelps() {
  const { org = "" } = useParams();
  const companies = useCompanies();
  const agentsQ = useAgents(org);
  const reduced = useReducedMotion();
  const [playing, setPlaying] = useState(true);
  const [agentId, setAgentId] = useState<string | null>(null);
  const loopRef = useRef<SVGSVGElement>(null);
  const mapRef = useRef<SVGSVGElement>(null);
  const feedRef = useRef<SVGSVGElement>(null);

  const company = companies.data?.find((c) => c.org_id === org);
  const name = company?.company_name ?? "Your business";
  const crm = company?.source_system === "hubspot" ? "HubSpot" : company?.source_system === "pipedrive" ? "Pipedrive" : "Your CRM";
  const view = agentsQ.data;
  const agents = view?.agents ?? [];
  const agent = agents.find((a) => a.id === agentId) ?? agents.find((a) => a.autonomy !== "suggest" && a.enabled) ?? agents[0];
  const events = view ? feedEvents(view.agents, view.pending, view.decided) : [];
  const animate = playing && !reduced;
  const step = useTicker(6, 2200, animate, null);
  const shownTick = useTicker(events.length + 3, 1300, animate, null);
  const shown = shownTick === null ? events.length : Math.min(shownTick + 1, events.length);

  const waiting = view?.pending.length ?? 0;
  const waitingMinutes = view?.pending.reduce((s, p) => s + p.minutes_saved, 0) ?? 0;
  const savedMinutes = view?.hours_saved.total_minutes ?? 0;
  const aiCost = agents.reduce((s, a) => s + (a.latest_run?.cost_usd ?? 0), 0);
  const file = (n: number, what: string) => `scope-${org}-${n}-${what}.png`;
  const saves: [RefObject<SVGSVGElement | null>, string][] = [
    [loopRef, file(1, "agent-loop")],
    [mapRef, file(2, "how-scope-connects")],
    [feedRef, file(3, "live-feed")],
  ];
  const save = async (i: number) => {
    const [ref, f] = saves[i]!;
    if (ref.current) await savePng(ref.current, f);
  };

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="How AI helps"
        description="Three pictures of how Scope's agents work for this business: one agent's loop, how Scope connects to your systems, and what the agents did today. Save each as a slide for a meeting."
      />
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={async () => {
            for (let i = 0; i < saves.length; i++) await save(i);
          }}
          className="min-h-11 rounded-full bg-ink px-5 text-sm font-medium text-surface"
        >
          Save all (3 images)
        </button>
        {!reduced && (
          <button
            type="button"
            aria-pressed={!playing}
            onClick={() => setPlaying((p) => !p)}
            className="min-h-11 rounded-full border border-line bg-surface px-4 text-sm font-medium hover:bg-surface-2"
          >
            {playing ? "Pause motion" : "Play motion"}
          </button>
        )}
        <span className="text-sm text-ink-3">Saved images are 2400 × 1350, still, with every step shown.</span>
      </div>

      {agentsQ.isError && <p role="alert">The agents could not be loaded. Reload the page to try again.</p>}
      {agentsQ.isPending && <p className="text-ink-3">Loading the agents…</p>}

      {agent && view && (
        <>
          <Card
            title="1. The agent loop"
            actions={<SaveButton label="Save image: the agent loop" onSave={() => save(0)} />}
          >
            <div className="mb-3 flex flex-wrap gap-2" role="group" aria-label="Show the loop for">
              {agents.map((a) => (
                <button
                  key={a.id}
                  type="button"
                  aria-pressed={a.id === agent.id}
                  onClick={() => setAgentId(a.id)}
                  className={`min-h-11 rounded-full border px-4 text-sm ${a.id === agent.id ? "border-ink bg-ink text-surface" : "border-line bg-surface hover:bg-surface-2"}`}
                >
                  {a.name}
                </button>
              ))}
            </div>
            <LoopVisual
              ref={loopRef}
              agent={agent}
              crm={crm}
              active={step}
              minutes={(agent.latest_run?.proposals ?? 0) * agent.minutes_saved_per_action}
            />
            <p className="sr-only">
              {loopSteps(agent, crm)
                .map((s, i) => `${i + 1}. ${s.title}: ${s.detail}`)
                .join(" ")}
            </p>
          </Card>

          <Card
            title="2. How Scope connects to your business"
            actions={<SaveButton label="Save image: how Scope connects" onSave={() => save(1)} />}
          >
            <MapVisual ref={mapRef} crm={crm} company={name} animate={animate} />
            <p className="mt-3 text-sm text-ink-2">
              Scope runs in the business's own AWS account. Connectors only read. AI runs on Amazon Bedrock, from an
              approved list and inside a monthly budget that stops it when reached. Outside tools join through MCP only
              if they are on the allowlist, and anything they return is treated as data. Every change waits for a
              person.
            </p>
          </Card>

          <Card
            title="3. Live feed"
            actions={<SaveButton label="Save image: the live feed" onSave={() => save(2)} />}
          >
            <FeedVisual
              ref={feedRef}
              company={name}
              events={events}
              shown={shown}
              waiting={waiting}
              waitingMinutes={waitingMinutes}
              savedMinutes={savedMinutes}
              aiCost={aiCost}
            />
            <ul className="sr-only">
              {events.map((e, i) => (
                <li key={i}>
                  {e.time}, {e.agent}: {e.text} {e.detail}
                </li>
              ))}
            </ul>
          </Card>
        </>
      )}
    </div>
  );
}
