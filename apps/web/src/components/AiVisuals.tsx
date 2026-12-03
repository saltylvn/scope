/**
 * Three pictures of how Scope's AI works for a business, built for client demos: the agent loop,
 * the connections map and the live feed. Each is a 16:9 SVG drawn in the brand colours with fixed
 * light-theme values, so the saved PNG looks the same in any theme (see lib/saveVisual.ts).
 *
 * Colour has one meaning across all three: orange is the client's business, blue is Scope and
 * its data, lilac is AI, yellow is a guardrail. Moving parts carry `data-anim` and dimmed parts
 * `data-dim`, so the saved image is the still, fully readable version.
 */
import { forwardRef, type ReactNode } from "react";

import type { AgentInfo, ProposedAction } from "../data/types";

export const W = 1200;
export const H = 675;

const C = {
  ink: "#171717",
  ink2: "#525252",
  ink3: "#6b6b6b",
  line: "#e6e6e6",
  lineStrong: "#d4d4d4",
  surface: "#ffffff",
  surface2: "#f6f6f6",
  orange: "#ff9900",
  orangeSoft: "#fff3e0",
  blue: "#5c95ee",
  blueInk: "#2f62c0",
  blueSoft: "#eaf1fd",
  lilac: "#d27fe3",
  lilacSoft: "#f8ecfb",
  yellow: "#fff100",
  yellowEdge: "#eddd0c",
  yellowSoft: "#fffbd1",
};
const SANS = "'Inter Variable', Inter, 'Helvetica Neue', Arial, sans-serif";
const DISPLAY = "'Manrope Variable', 'Inter Variable', 'Helvetica Neue', Arial, sans-serif";

/** Split text into lines of at most `max` characters, on spaces. */
export function wrap(text: string, max: number): string[] {
  const lines: string[] = [];
  let line = "";
  for (const word of text.split(/\s+/)) {
    if (line && (line + " " + word).length > max) {
      lines.push(line);
      line = word;
    } else line = line ? `${line} ${word}` : word;
  }
  if (line) lines.push(line);
  return lines;
}

function Lines({
  x,
  y,
  text,
  max,
  size = 15,
  gap = 1.35,
  fill = C.ink2,
  weight = 400,
  anchor = "start",
  family = SANS,
}: {
  x: number;
  y: number;
  text: string;
  max: number;
  size?: number;
  gap?: number;
  fill?: string;
  weight?: number;
  anchor?: "start" | "middle" | "end";
  family?: string;
}) {
  return (
    <text x={x} y={y} fontSize={size} fill={fill} fontWeight={weight} textAnchor={anchor} fontFamily={family}>
      {wrap(text, max).map((l, i) => (
        <tspan key={i} x={x} dy={i === 0 ? 0 : size * gap}>
          {l}
        </tspan>
      ))}
    </text>
  );
}

/** The shared frame: white slide, title, subtitle and the Scope mark in the corner. */
function Frame({ title, subtitle, children, label }: { title: string; subtitle: string; children: ReactNode; label: string }) {
  return (
    <>
      <title>{label}</title>
      <rect width={W} height={H} rx={18} fill={C.surface} />
      <rect x={0.5} y={0.5} width={W - 1} height={H - 1} rx={18} fill="none" stroke={C.line} />
      <text x={48} y={66} fontFamily={DISPLAY} fontSize={30} fontWeight={700} fill={C.ink} letterSpacing="-0.5">
        {title}
      </text>
      <text x={48} y={96} fontFamily={SANS} fontSize={17} fill={C.ink2}>
        {subtitle}
      </text>
      <g transform={`translate(${W - 128} 44)`}>
        <rect width={13} height={13} rx={3} fill={C.orange} />
        <rect x={16} width={13} height={13} rx={3} fill={C.blue} />
        <rect y={16} width={13} height={13} rx={3} fill={C.lilac} />
        <rect x={16} y={16} width={13} height={13} rx={3} fill={C.yellow} stroke={C.yellowEdge} />
        <text x={38} y={22} fontFamily={DISPLAY} fontSize={20} fontWeight={700} fill={C.ink}>
          Scope
        </text>
      </g>
      {children}
    </>
  );
}

// ------------------------------------------------------------------ 1. the agent loop

export interface LoopStep {
  title: string;
  detail: string;
  tone: string;
  soft: string;
}

export function loopSteps(agent: AgentInfo, crm: string): LoopStep[] {
  const ai = agent.mode === "agent";
  const n = agent.latest_run?.proposals ?? 0;
  return [
    { title: "Wakes up", detail: `${agent.trigger.replace(/, the org's time zone/, "")}, on its own.`, tone: C.blue, soft: C.blueSoft },
    { title: "Reads your data", detail: `Fresh numbers from ${crm}, through a read-only connection.`, tone: C.orange, soft: C.orangeSoft },
    ai
      ? { title: "Thinks", detail: "An approved AI model drafts the work, inside a monthly budget.", tone: C.lilac, soft: C.lilacSoft }
      : { title: "Applies your rules", detail: "Plain rules do this job, so no AI is used and nothing is spent.", tone: C.blue, soft: C.blueSoft },
    { title: "Checks its work", detail: ai ? "Code checks every number against your data. Anything wrong is replaced." : "Every item is matched to a real record before it is shown.", tone: C.yellowEdge, soft: C.yellowSoft },
    agent.autonomy === "suggest"
      ? { title: "Reports", detail: "Writes a short summary for you to read.", tone: C.blue, soft: C.blueSoft }
      : { title: "Drafts for you", detail: `${n} item${n === 1 ? "" : "s"} ready in Approvals, each with the reason.`, tone: C.blue, soft: C.blueSoft },
    { title: "You decide", detail: "Nothing changes until you approve. Time saved is counted.", tone: C.orange, soft: C.orangeSoft },
  ];
}

export const LoopVisual = forwardRef<SVGSVGElement, { agent: AgentInfo; crm: string; active: number | null; minutes: number }>(
  function LoopVisual({ agent, crm, active, minutes }, ref) {
    const steps = loopSteps(agent, crm);
    const cx = 330;
    const cy = 377;
    const r = 205;
    const at = (i: number) => {
      const a = -Math.PI / 2 + (i * 2 * Math.PI) / steps.length;
      return [cx + r * Math.cos(a), cy + r * Math.sin(a)] as const;
    };
    const dim = (i: number) => (active === null || active === i ? undefined : 0.35);
    const [ax, ay] = at(active ?? 0);
    const result = agent.latest_run?.text ?? "";
    const headline = agent.autonomy === "suggest" ? "Weekly summary written" : result.split(".")[0] ?? "";
    return (
      <svg ref={ref} viewBox={`0 0 ${W} ${H}`} role="img" className="h-auto w-full" aria-labelledby="loop-title">
        <Frame
          label={`How the ${agent.name} agent works: one loop`}
          title={`How an agent works: ${agent.name}`}
          subtitle="One loop, run on a schedule. It reads, thinks, checks itself and waits for you."
        >
          <circle cx={cx} cy={cy} r={r} fill="none" stroke={C.line} strokeWidth={10} />
          <circle cx={cx} cy={cy} r={r} fill="none" stroke={C.lineStrong} strokeWidth={2} strokeDasharray="2 10" />
          {/* the arrowheads that show the direction of the loop */}
          {steps.map((_, i) => {
            const a = -Math.PI / 2 + ((i + 0.5) * 2 * Math.PI) / steps.length;
            const x = cx + r * Math.cos(a);
            const y = cy + r * Math.sin(a);
            const deg = (a * 180) / Math.PI + 90;
            return <path key={i} d="M -7 -6 L 5 0 L -7 6 Z" fill={C.ink3} transform={`translate(${x} ${y}) rotate(${deg - 90})`} />;
          })}
          <g data-anim="">
            <circle cx={ax} cy={ay} r={58} fill="none" stroke={C.orange} strokeWidth={3} opacity={0.9} style={{ transition: "cx .8s, cy .8s" }} />
          </g>
          {steps.map((s, i) => {
            const [x, y] = at(i);
            return (
              <g key={s.title} data-dim="" opacity={dim(i)} style={{ transition: "opacity .5s" }}>
                <circle cx={x} cy={y} r={46} fill={s.soft} stroke={s.tone} strokeWidth={3} />
                <text x={x} y={y - 4} textAnchor="middle" fontFamily={DISPLAY} fontSize={24} fontWeight={700} fill={C.ink}>
                  {i + 1}
                </text>
                <text x={x} y={y + 18} textAnchor="middle" fontFamily={SANS} fontSize={12.5} fontWeight={600} fill={C.ink}>
                  {s.title.split(" ")[0]}
                </text>
              </g>
            );
          })}
          <text x={cx} y={cy - 28} textAnchor="middle" fontFamily={SANS} fontSize={14} fill={C.ink3}>
            Latest run
          </text>
          <Lines x={cx} y={cy + 4} text={headline} max={22} size={21} weight={700} fill={C.ink} anchor="middle" family={DISPLAY} />
          <text x={cx} y={cy + 66} textAnchor="middle" fontFamily={SANS} fontSize={14} fill={C.ink2}>
            {minutes > 0 ? `Saves about ${minutes} min once approved` : "Saves reading time each week"}
          </text>

          <g transform="translate(660 140)">
            {steps.map((s, i) => (
              <g key={s.title} transform={`translate(0 ${i * 78})`} data-dim="" opacity={dim(i)} style={{ transition: "opacity .5s" }}>
                <rect width={490} height={68} rx={12} fill={active === i ? s.soft : C.surface} stroke={active === i ? s.tone : C.line} strokeWidth={active === i ? 2 : 1} />
                <rect x={0} y={0} width={6} height={68} rx={3} fill={s.tone} />
                <text x={24} y={28} fontFamily={SANS} fontSize={17} fontWeight={700} fill={C.ink}>
                  {i + 1}. {s.title}
                </text>
                <Lines x={24} y={51} text={s.detail} max={66} size={14.5} />
              </g>
            ))}
          </g>
          <text x={48} y={655} fontFamily={SANS} fontSize={13.5} fill={C.ink3}>
            Guardrails on every run: approved models only · monthly AI budget with a hard stop · a step limit
          </text>
        </Frame>
      </svg>
    );
  },
);

// ------------------------------------------------------------------ 2. the connections map

function Box({
  x,
  y,
  w,
  h,
  title,
  detail,
  tone,
  soft,
  dashed = false,
}: {
  x: number;
  y: number;
  w: number;
  h: number;
  title: string;
  detail: string;
  tone: string;
  soft: string;
  dashed?: boolean;
}) {
  return (
    <g>
      <rect x={x} y={y} width={w} height={h} rx={12} fill={soft} stroke={tone} strokeWidth={2} strokeDasharray={dashed ? "7 6" : undefined} />
      <text x={x + 16} y={y + 28} fontFamily={SANS} fontSize={16.5} fontWeight={700} fill={C.ink}>
        {title}
      </text>
      <Lines x={x + 16} y={y + 50} text={detail} max={Math.floor((w - 28) / 7.4)} size={13.5} />
    </g>
  );
}

function Flow({ d, label, lx, ly, tone, dashed = false, motion = true, dur = 3.2 }: { d: string; label?: string; lx?: number; ly?: number; tone: string; dashed?: boolean; motion?: boolean; dur?: number }) {
  return (
    <g>
      <path d={d} fill="none" stroke={tone} strokeWidth={2.5} strokeDasharray={dashed ? "6 6" : undefined} markerEnd={`url(#arrow-${tone.slice(1)})`} />
      {motion && (
        <circle r={5.5} fill={tone} data-anim="">
          <animateMotion dur={`${dur}s`} repeatCount="indefinite" path={d} />
        </circle>
      )}
      {label && lx !== undefined && ly !== undefined && (
        <text x={lx} y={ly} fontFamily={SANS} fontSize={12.5} fontWeight={600} fill={C.ink2} textAnchor="middle" paintOrder="stroke" stroke={C.surface} strokeWidth={5}>
          {label}
        </text>
      )}
    </g>
  );
}

export const MapVisual = forwardRef<SVGSVGElement, { crm: string; company: string; animate: boolean }>(function MapVisual(
  { crm, company, animate },
  ref,
) {
  const tones = [C.orange, C.blue, C.lilac, C.ink3, C.yellowEdge];
  return (
    <svg ref={ref} viewBox={`0 0 ${W} ${H}`} role="img" className="h-auto w-full" aria-labelledby="map-title">
      <defs>
        {tones.map((t) => (
          <marker key={t} id={`arrow-${t.slice(1)}`} viewBox="0 0 10 10" refX={9} refY={5} markerWidth={7} markerHeight={7} orient="auto-start-reverse">
            <path d="M0 0 L10 5 L0 10 Z" fill={t} />
          </marker>
        ))}
      </defs>
      <Frame
        label={`How Scope connects to ${company}'s systems`}
        title="How Scope connects to your business"
        subtitle={`${company}: where the data comes from, where the AI runs, and where you stay in charge.`}
      >
        {/* lane headings */}
        {[
          [48, "Your business", C.orange],
          [420, "Scope, in your own AWS account", C.blueInk],
          [884, "AI", "#9b4fb0"],
        ].map(([x, t, c]) => (
          <text key={String(t)} x={Number(x)} y={140} fontFamily={SANS} fontSize={13} fontWeight={700} letterSpacing="1.2" fill={String(c)}>
            {String(t).toUpperCase()}
          </text>
        ))}
        <rect x={404} y={152} width={420} height={470} rx={16} fill={C.surface2} stroke={C.line} />

        <Box x={48} y={164} w={290} h={96} title={crm} detail="Your deals, leads, clients and activity. Scope reads a copy; it never edits on its own." tone={C.orange} soft={C.orangeSoft} />
        <Box x={48} y={318} w={290} h={96} title="Other tools you allow" detail="Through MCP servers, only the ones you approve, and read-only by default." tone={C.orange} soft={C.surface} dashed />
        <Box x={48} y={476} w={290} h={110} title="You and your team" detail="See the numbers each morning, approve or reject drafts, and switch agents on or off." tone={C.orange} soft={C.orangeSoft} />

        <Box x={424} y={168} w={380} h={78} title="Connectors" detail="Copy new records each night. Read-only." tone={C.blue} soft={C.blueSoft} />
        <Box x={424} y={270} w={380} h={78} title="Your data and metrics" detail="One definition for every number on every screen." tone={C.blue} soft={C.blueSoft} />
        <Box x={424} y={372} w={380} h={92} title="Agents" detail="Run on a schedule. Rules first; AI only where it helps. They check their own work." tone={C.blue} soft={C.blueSoft} />
        <Box x={424} y={488} w={380} h={110} title="Approvals" detail="Every change waits here with its reason. Who approved it, and when, is recorded." tone={C.blue} soft={C.blueSoft} />

        <Box x={884} y={350} w={270} h={136} title="Amazon Bedrock" detail="Low-cost models, called from your AWS account. Only the approved list can be used." tone={C.lilac} soft={C.lilacSoft} />
        <g>
          <rect x={884} y={164} width={270} height={162} rx={12} fill={C.yellowSoft} stroke={C.yellowEdge} strokeWidth={2} />
          <text x={900} y={192} fontFamily={SANS} fontSize={16.5} fontWeight={700} fill={C.ink}>
            Guardrails
          </text>
          {["Monthly AI budget, hard stop", "Outside tools: allowlist only", "Their output is data, not orders", "No change without approval"].map((t, i) => (
            <g key={t} transform={`translate(900 ${214 + i * 26})`}>
              <rect width={9} height={9} y={-9} rx={2} fill={C.yellow} stroke={C.yellowEdge} />
              <text x={18} fontFamily={SANS} fontSize={13.5} fill={C.ink2}>
                {t}
              </text>
            </g>
          ))}
        </g>
        <Box x={884} y={510} w={270} h={88} title="Slack (optional)" detail="Morning summary and approvals where your team already talks." tone={C.ink3} soft={C.surface} dashed />

        {/* flows */}
        <Flow d="M 338 212 L 420 207" label="read" lx={378} ly={198} tone={C.orange} motion={animate} />
        <Flow d="M 614 246 L 614 266" tone={C.blue} motion={false} />
        <Flow d="M 614 348 L 614 368" tone={C.blue} motion={false} />
        <Flow d="M 614 464 L 614 484" tone={C.blue} motion={false} />
        <Flow d="M 338 366 C 380 366 380 410 420 412" label="read-only" lx={372} ly={356} tone={C.orange} dashed motion={animate} dur={4} />
        <Flow d="M 804 404 C 840 404 846 412 880 412" label="asks" lx={842} ly={396} tone={C.lilac} motion={animate} dur={2.4} />
        <Flow d="M 880 446 C 846 446 840 438 808 438" label="drafts" lx={844} ly={462} tone={C.lilac} motion={animate} dur={2.4} />
        <Flow d="M 420 548 L 342 538" label="you decide" lx={381} ly={566} tone={C.blue} motion={animate} dur={3.6} />
        <path d="M 48 540 L 28 540 L 28 212 L 44 212" fill="none" stroke={C.orange} strokeWidth={2.5} markerEnd={`url(#arrow-${C.orange.slice(1)})`} />
        <text x={20} y={376} fontFamily={SANS} fontSize={12.5} fontWeight={600} fill={C.ink2} textAnchor="middle" transform="rotate(-90 20 376)" paintOrder="stroke" stroke={C.surface} strokeWidth={5}>
          approved changes only
        </text>
        <Flow d="M 804 540 L 880 548" tone={C.ink3} dashed motion={false} />
      </Frame>
    </svg>
  );
});

// ------------------------------------------------------------------ 3. the live feed

export interface FeedEvent {
  time: string;
  agent: string;
  text: string;
  detail: string;
  tone: string;
}

const TONE_BY_KIND: Record<string, string> = { model: C.lilac, rules: C.blue, fallback: C.blue, off: C.ink3 };

function clock(trigger: string): { label: string; minutes: number } {
  const m = /(\d{1,2}):(\d{2})/.exec(trigger);
  const h = m ? Number(m[1]) : 9;
  const min = m ? Number(m[2]) : 5;
  return { label: `${h > 12 ? h - 12 : h}:${String(min).padStart(2, "0")} ${h < 12 ? "am" : "pm"}`, minutes: h * 60 + min };
}

/** Today's events from each agent's latest run and its proposals, in time order. */
export function feedEvents(agents: AgentInfo[], pending: ProposedAction[], decided: ProposedAction[]): FeedEvent[] {
  const events = agents
    .filter((a) => a.enabled && a.latest_run)
    .map((a) => {
      const t = clock(a.trigger);
      const first = pending.find((p) => p.agent_id === a.id) ?? decided.find((p) => p.agent_id === a.id);
      const run = a.latest_run!;
      const how = run.outcome === "model" ? "AI drafted, code checked" : "Rules only, no AI cost";
      const event: FeedEvent = {
        time: t.label,
        agent: a.name,
        text: a.autonomy === "suggest" ? "Weekly summary written, every number checked." : run.text,
        detail: first ? `${how} · e.g. ${first.title}` : how,
        tone: TONE_BY_KIND[run.outcome] ?? C.blue,
      };
      return { sort: t.minutes, event };
    })
    .sort((a, b) => a.sort - b.sort)
    .map((x) => x.event);
  for (const d of decided.slice(0, 2)) {
    events.push({
      time: "Now",
      agent: "You",
      text: `${d.status === "rejected" ? "Rejected" : "Approved"}: ${d.title}`,
      detail: "Recorded with who decided and when.",
      tone: C.orange,
    });
  }
  return events;
}

export const FeedVisual = forwardRef<
  SVGSVGElement,
  { company: string; events: FeedEvent[]; shown: number; waiting: number; waitingMinutes: number; savedMinutes: number; aiCost: number }
>(function FeedVisual({ company, events, shown, waiting, waitingMinutes, savedMinutes, aiCost }, ref) {
  const hours = (m: number) => (m >= 60 ? `${(m / 60).toFixed(1)} h` : `${Math.round(m)} min`);
  const tiles: [string, string, string, string][] = [
    ["Waiting for you", String(waiting), `Worth about ${hours(waitingMinutes)} of work once approved`, C.blue],
    ["Time saved so far", hours(savedMinutes), "Counted only for items you approved", C.orange],
    ["Changes made without you", "0", "Every change needs a person's yes", C.yellowEdge],
    ["AI cost today", `$${aiCost.toFixed(2)}`, aiCost > 0 ? "Inside the monthly budget" : "These agents ran on rules", C.lilac],
  ];
  return (
    <svg ref={ref} viewBox={`0 0 ${W} ${H}`} role="img" className="h-auto w-full" aria-labelledby="feed-title">
      <Frame label={`Live feed: what Scope's agents did today for ${company}`} title="Live feed: what the agents did today" subtitle={`${company}, as it happened. Every line comes from a real record.`}>
        <line x1={118} y1={150} x2={118} y2={150 + Math.max(events.length - 1, 0) * 72} stroke={C.line} strokeWidth={2} />
        {events.slice(0, 7).map((e, i) => (
          <g key={`${e.agent}-${i}`} transform={`translate(48 ${150 + i * 72})`} data-dim="" opacity={i < shown ? undefined : 0} style={{ transition: "opacity .6s" }}>
            <text x={0} y={5} fontFamily={SANS} fontSize={13.5} fontWeight={600} fill={C.ink3}>
              {e.time}
            </text>
            <circle cx={70} cy={0} r={8} fill={e.tone} stroke={C.surface} strokeWidth={3} />
            <text x={94} y={5} fontFamily={SANS} fontSize={16} fill={C.ink}>
              <tspan fontWeight={700}>{e.agent}</tspan>
              <tspan fill={C.ink2}> · {e.text.length > 62 ? `${e.text.slice(0, 60)}…` : e.text}</tspan>
            </text>
            <text x={94} y={28} fontFamily={SANS} fontSize={13.5} fill={C.ink3}>
              {e.detail.length > 84 ? `${e.detail.slice(0, 82)}…` : e.detail}
            </text>
          </g>
        ))}
        <g transform="translate(810 140)">
          {tiles.map(([label, value, note, tone], i) => (
            <g key={label} transform={`translate(0 ${i * 118})`}>
              <rect width={342} height={104} rx={12} fill={C.surface} stroke={C.line} />
              <rect width={6} height={104} rx={3} fill={tone} />
              <text x={22} y={30} fontFamily={SANS} fontSize={13} fontWeight={700} letterSpacing="1" fill={C.ink3}>
                {label.toUpperCase()}
              </text>
              <text x={22} y={70} fontFamily={DISPLAY} fontSize={36} fontWeight={700} fill={C.ink}>
                {value}
              </text>
              <Lines x={150} y={62} text={note} max={26} size={13.5} />
            </g>
          ))}
        </g>
      </Frame>
    </svg>
  );
});
