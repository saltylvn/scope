import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, describe, expect, it } from "vitest";

import { Providers, routes } from "./App";
import {
  AccessDenied,
  type AgentsView,
  type DataSource,
  type Goal,
  type Health,
  type Insights,
  type MetricDef,
  type OrgSettings,
  type ProposedAction,
  type Readiness,
  type Review,
  type Row,
  SlackView,
} from "./data/types";

const METRICS: MetricDef[] = [
  { id: "won_revenue_qtd", label: "Won this quarter", description: "Won since the quarter began.", unit: "usd", grain: "quarter", sql: "SELECT 1 AS value", records: "RECORDS won" },
  { id: "stale_deals", label: "Stale deals", description: "No change in 30 days.", unit: "count", grain: "snapshot", sql: "SELECT 2 AS value", records: "RECORDS stale" },
  { id: "forecast_upside", label: "Upside this quarter", description: "Amount beyond the forecast.", unit: "usd", grain: "quarter", sql: "SELECT 0 AS value", records: "RECORDS upside" },
  { id: "pace", label: "Pace", description: "Won plus forecast over goal.", unit: "percent", grain: "quarter", sql: "SELECT 0.85 AS value", records: null },
];

/** A data source with fixed answers; `queries` records every SQL string the screens ran. */
const HEALTH: Health = {
  latest: [
    { component: "transform", status: "failed", started_at: "2026-12-02T10:24:00Z", finished_at: "2026-12-02T10:24:05Z", detail: { error: "FileNotFoundError" } },
    { component: "sync", status: "succeeded", started_at: "2026-12-02T10:23:00Z", finished_at: "2026-12-02T10:23:40Z", detail: { seconds: 40 } },
  ],
  runs: [],
};

const change = (measure: string, label: string, value: number, average: number, tone: "good" | "bad" | "neutral", headline: string) => ({
  measure, label, unit: "count" as const, value, previous: value, average, vs_average: (value - average) / average,
  direction: value > average ? ("up" as const) : ("down" as const), tone, score: Math.abs(value - average) / average, headline,
});
const REVIEWS: Review[] = [
  {
    week_start: "2026-11-23", week_end: "2026-11-29", summary: "2 measures moved more than 25% from the 8-week average.", narrative: null,
    top: [
      change("deals_lost", "Deals lost", 4, 0.6, "bad", "Deals lost: 4, up 567% on the 8-week average of 0.6 (last week 4)"),
      change("deals_won", "Deals won", 3, 1, "good", "Deals won: 3, up 200% on the 8-week average of 1 (last week 3)"),
    ],
    measures: [change("deals_lost", "Deals lost", 4, 0.6, "bad", "x"), change("deals_won", "Deals won", 3, 1, "good", "y")],
  },
  { week_start: "2026-11-16", week_end: "2026-11-22", summary: "A steady week: nothing moved more than 25% from the 8-week average.", narrative: null, top: [], measures: [] },
];
const INSIGHTS: Insights = { as_of: "2026-12-02", cards: [] };
const check = (id: string, area: string, good: number, total: number, points: number, fix: string | null) => ({
  id, area, good, total, rate: good / total, points, label: `${good} of ${total} ${id.replace(/_/g, " ")}`, fix,
});
const READINESS: Readiness = {
  as_of: "2026-12-02", score: 78, status: "Needs work", threshold: 70,
  summary: "Readiness 78 of 100. Held down by activity logging. 3 agents of 5 can be switched on now.",
  areas: [
    { id: "completeness", label: "Record completeness", score: 92, status: "Ready", holding_down: null, checks: [check("contacts_with_email", "completeness", 98, 100, 100, null)] },
    { id: "activity", label: "Activity logging", score: 42, status: "Needs work", holding_down: "1755 of 2314 calls linked", checks: [check("activities_linked_to_deal", "activity", 1755, 2314, 42, "Log calls against the deal: 559 are not linked.")] },
  ],
  fixes: [{ check: "activities_linked_to_deal", area: "activity", fix: "Log calls against the deal: 559 are not linked." }],
  agents: [
    { id: "pipeline_hygiene", name: "Pipeline hygiene", does: "Finds stale deals.", ready: true, why: "Safe to switch on: record completeness scores 92." },
    { id: "briefing", name: "Briefing", does: "Writes the weekly review.", ready: false, why: "Not yet: activity logging scores 42 (needs 70)." },
  ],
};
const BUILT_GOAL: Goal = { period: "2026-Q4", metric: "won_revenue", target: 335000, owner_id: null };
const SETTINGS: OrgSettings = {
  time_zone: "America/Los_Angeles",
  lead_response: { target_minutes: 60, business_days: [1, 2, 3, 4, 5], day_start: "09:00", day_end: "17:00" },
};

const SLACK: SlackView = {
  as_of: "2026-12-04",
  time_zone: "America/Los_Angeles",
  channel: "#sales",
  models: "off",
  note: "Recorded instead of sent.",
  methods: ["chat.postMessage", "chat.update"],
  messages: [
    {
      ts: "1764864300.000000",
      persona: "Scope Approvals",
      icon: ":white_check_mark:",
      text: "Needs a decision: Follow up on Acme",
      blocks: [
        { type: "section", text: { type: "mrkdwn", text: "*Follow up on Acme*\nNo activity in 40 days &amp; past due" } },
        {
          type: "actions",
          elements: [
            { type: "button", action_id: "scope_approve", text: { type: "plain_text", text: "Approve" }, value: "a1", style: "primary" },
            { type: "button", action_id: "scope_reject", text: { type: "plain_text", text: "Reject" }, value: "a1" },
          ],
        },
      ],
      thread: [],
    },
    {
      ts: "1764872000.000000",
      persona: "Sales lead",
      icon: "",
      person: true,
      text: "@Scope What's our total open pipeline right now?",
      blocks: [],
      thread: [
        {
          ts: "1764872002.000000",
          persona: "Scope Analyst",
          icon: ":bar_chart:",
          text: "Open pipeline: $120,000",
          blocks: [
            { type: "section", text: { type: "mrkdwn", text: "*Open pipeline:* $120,000" } },
            { type: "context", elements: [{ type: "mrkdwn", text: "How this was calculated:\n```SELECT sum(amount) AS value FROM ask_deals```" }] },
          ],
        },
      ],
    },
  ],
};

function fakeSource(health: () => Promise<Health> = async () => HEALTH): DataSource & { queries: string[] } {
  const queries: string[] = [];
  let goals: Goal[] = [BUILT_GOAL];
  const rows: Record<string, Row[]> = {
    "RECORDS upside": [
      { id: "u1", company_name: "Harbor Dental", stage: "proposal", amount: 50000, win_rate: 0.4, upside_amount: 30000, cumulative_upside: 30000 },
      { id: "u2", company_name: "Juniper Labs", stage: "proposal", amount: 20000, win_rate: 0.4, upside_amount: 12000, cumulative_upside: 42000 },
      { id: "u3", company_name: "Kestrel Farms", stage: "demo", amount: 10000, win_rate: 0.2, upside_amount: 8000, cumulative_upside: 50000 },
    ],
    "RECORDS stale": [
      { id: "d1", company_name: "Bayview Vineyards", amount: 12000 },
      { id: "d2", company_name: "Quarry Outfitters", amount: 8000 },
    ],
  };
  const decisions: Record<string, "approved" | "rejected"> = {};
  const action: ProposedAction = {
    id: "a1",
    kind: "create_task",
    target: { type: "deal", id: "d1", name: "Bayview Vineyards" },
    title: "Follow up on Bayview Vineyards (proposal)",
    preview: "Task for Ana: call Bayview Vineyards about the $12,000 deal.",
    reason: "No stage change or activity in 41 days.",
    agent_id: "pipeline_hygiene",
    minutes_saved: 6,
  };
  const switches: Record<string, boolean> = {};
  const agentsView = (): AgentsView => {
    const status = decisions[action.id];
    const all = [{ ...action, status: status ?? "pending" } as ProposedAction];
    const approved = status === "approved" ? 6 : 0;
    return {
      agents: [
        {
          id: "pipeline_hygiene",
          name: "Pipeline hygiene",
          persona: "Scope Pipeline",
          purpose: "Finds stale deals and drafts the follow-up.",
          trigger: "Weekday mornings",
          mode: "agent",
          autonomy: "act_with_approval",
          model_tier: "small",
          enabled: switches.pipeline_hygiene ?? true,
          minutes_saved_per_action: 6,
          latest_run: { outcome: "rules", text: "1 follow-up proposed.", reason: "models are off for this deployment", proposals: 1, cost_usd: 0 },
        },
      ],
      pending: all.filter((a) => a.status === "pending"),
      decided: all.filter((a) => a.status !== "pending"),
      hours_saved: { by_agent: approved ? { pipeline_hygiene: { items: 1, minutes: 6 } } : {}, total_minutes: approved, total_hours: approved / 60 },
      can_decide: true,
    };
  };
  return {
    kind: "demo",
    queries,
    companies: async () => [
      { org_id: "acme", company_name: "Acme Co", source_system: "hubspot" },
      { org_id: "birch", company_name: "Birch Ltd", source_system: "pipedrive" },
    ],
    metrics: async () => METRICS,
    ask: async (_org, question) =>
      question.toLowerCase().includes("won")
        ? {
            answered: true,
            question,
            source: "rules",
            rule: "won_this_quarter",
            label: "Won this quarter",
            unit: "usd",
            figure: 260900,
            period: "2026-Q4 (Oct 1 to Dec 2)",
            sql: "SELECT sum(amount) AS value FROM ask_deals WHERE status = 'won'",
            columns: ["value"],
            rows: [],
          }
        : { answered: false, question, source: "none", text: "That is not one of the reviewed questions yet." },
    snapshot: async (org) => ({
      as_of: "2026-12-02",
      marts: [],
      metrics: (org === "acme"
        ? { won_revenue_qtd: 260900, stale_deals: 2, pace: 0.8479, weighted_forecast: 40000, revenue_goal: 335000, goal_gap: 34100, forecast_upside: 50000 }
        : { won_revenue_qtd: 5000, stale_deals: 0, pace: 1.2 }) as Record<string, number>,
      quarter: "2026-Q4",
      goals: [BUILT_GOAL],
      settings: SETTINGS,
    }),
    query: async (_org, sql) => {
      queries.push(sql);
      return rows[sql] ?? [];
    },
    health,
    reviews: async () => REVIEWS,
    insights: async () => INSIGHTS,
    readiness: async () => READINESS,
    slack: async () => SLACK,
    settings: async () => ({ goals, settings: SETTINGS, can_edit_goals: true, can_edit_settings: false }),
    saveGoal: async (_org, goal) => (goals = [goal]),
    agents: async () => agentsView(),
    decide: async (_org, id, d) => {
      decisions[id] = d === "approve" ? "approved" : "rejected";
      return agentsView();
    },
    setAgent: async (_org, id, on) => {
      switches[id] = on;
      return agentsView();
    },
    // Won 260,900 plus a weighted forecast of 40,000, over the goal: what the metric SQL does.
    withGoals: async (_org, next) => {
      const target = next[0]!.target;
      return { revenue_goal: target, pace: (260900 + 40000) / target, goal_gap: Math.max(target - 300900, 0) };
    },
  };
}

function renderAt(path: string, source = fakeSource()) {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(
    <Providers source={source}>
      <RouterProvider router={router} />
    </Providers>,
  );
  return { router, source };
}

afterEach(cleanup);

describe("app", () => {
  it("opens the first company's overview", async () => {
    const { router } = renderAt("/");
    await waitFor(() => expect(router.state.location.pathname).toBe("/acme/overview"));
    expect(await screen.findByText("$260.9K", { selector: "[data-metric]" })).toBeTruthy();
    expect(screen.getByRole("note").textContent).toMatch(/demo on generated data/);
    expect(screen.getAllByText(/Behind pace/).length).toBeGreaterThan(0);
  });

  it("headline numbers come from the snapshot without running SQL", async () => {
    const { source } = renderAt("/acme/overview");
    await screen.findByText("$260.9K", { selector: "[data-metric]" });
    expect(source.queries).toEqual([]);
  });

  it("a number opens the records behind it", async () => {
    renderAt("/acme/pipeline");
    fireEvent.click(await screen.findByText("2", { selector: "[data-metric='stale_deals']" }));
    await screen.findByRole("table", { name: "Stale deals records" });
    const panel = within(screen.getByRole("region", { name: "Records" }));
    expect(panel.getByText("Bayview Vineyards")).toBeTruthy();
    expect(panel.getByTestId("range").textContent).toBe("1–2 of 2");
    expect(screen.queryByText("d1")).toBeNull(); // internal ids are hidden
  });

  it("the gap view lists deals, biggest upside first, until the gap is covered", async () => {
    renderAt("/acme/pipeline");
    expect(await screen.findByText("Gap $34.1K")).toBeTruthy();
    const table = await screen.findByRole("table", { name: "Deals that close the gap" });
    expect(within(table).getByText("Harbor Dental")).toBeTruthy();
    expect(within(table).getByText("Juniper Labs")).toBeTruthy(); // running total 42,000 covers 34,100
    expect(within(table).queryByText("Kestrel Farms")).toBeNull();
    expect(screen.getByText(/Closing these 2 deals/)).toBeTruthy();
  });

  it("the weekly review lists the top changes and switches weeks", async () => {
    renderAt("/acme/review");
    const top = await screen.findByRole("list", { name: "Top changes" });
    const items = within(top).getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(items).toHaveLength(2);
    expect(items[0]).toMatch(/Worse.*Deals lost: 4, up 567%/);
    expect(items[1]).toMatch(/Better.*Deals won: 3, up 200%/);
    expect(within(screen.getByRole("table", { name: "Every measure" })).getByText("0.6")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Nov 16/ }));
    expect(await screen.findByText(/A steady week/)).toBeTruthy();
    expect(screen.queryByRole("list", { name: "Top changes" })).toBeNull();
  });

  it("the readiness check shows the score, what holds it down, and which agents can start", async () => {
    renderAt("/acme/readiness");
    expect((await screen.findByTestId("readiness-score")).textContent).toBe("78");
    const areas = within(screen.getByRole("list", { name: "Areas" })).getAllByRole("listitem");
    expect(areas[1]!.textContent).toMatch(/Activity logging.*42.*Needs work.*Holding it down/);
    expect(within(screen.getByRole("list", { name: "Fixes" })).getByText(/559 are not linked/)).toBeTruthy();
    const agents = within(screen.getByRole("list", { name: "Agents" })).getAllByRole("listitem");
    expect(agents.map((a) => a.textContent)).toEqual([expect.stringMatching(/^.Ready.*Pipeline hygiene/), expect.stringMatching(/^.Not yet.*Briefing.*needs 70/)]);
  });

  it("saving a goal moves pace and the gap without a rebuild", async () => {
    const { source } = renderAt("/acme/settings");
    const input = await screen.findByLabelText("Goal in US dollars");
    expect((input as HTMLInputElement).value).toBe("335000");
    fireEvent.change(input, { target: { value: "300,000" } });
    fireEvent.click(screen.getByRole("button", { name: "Save goal" }));
    expect((await screen.findByRole("status")).textContent).toMatch(/Saved/);
    expect(await screen.findByRole("button", { name: /Back to \$335/ })).toBeTruthy();
    cleanup();
    renderAt("/acme/pipeline", source); // the same source: the saved goal is kept
    expect(await screen.findByText("Goal covered")).toBeTruthy();
  });

  it("Info shows the definition and the SQL", async () => {
    renderAt("/acme/overview");
    fireEvent.click(await screen.findByRole("button", { name: "About Won this quarter" }));
    const help = await screen.findByRole("complementary", { name: "Help" });
    expect(help.textContent).toContain("Won since the quarter began.");
    expect(help.textContent).toContain("SELECT 1 AS value");
  });

  it("the company switcher keeps the current screen", async () => {
    const { router } = renderAt("/acme/leads");
    const select = (await screen.findAllByRole("combobox"))[0]!;
    await screen.findByRole("option", { name: /Birch Ltd/ });
    fireEvent.change(select, { target: { value: "birch" } });
    await waitFor(() => expect(router.state.location.pathname).toBe("/birch/leads"));
  });

  it("the architecture page renders", async () => {
    renderAt("/architecture");
    expect(await screen.findByRole("heading", { name: "How this demo works" })).toBeTruthy();
    expect(screen.getByRole("table", { name: "Free-tier budget" })).toBeTruthy();
  });

  it("Settings shows each pipeline step's health, in order, and flags a failure", async () => {
    renderAt("/acme/settings");
    const steps = await screen.findByRole("list", { name: "Pipeline steps" });
    const items = within(steps).getAllByRole("listitem").map((li) => li.textContent);
    expect(items[0]).toMatch(/^Sync.*Working/);
    expect(items[1]).toMatch(/^Transform.*Failed/);
    expect(screen.getByText("Needs attention")).toBeTruthy();
  });

  it("Settings tells a member that health is for owners and leads", async () => {
    renderAt("/acme/settings", fakeSource(async () => { throw new AccessDenied("no"); }));
    expect(await screen.findByText(/Only the owner and leads/)).toBeTruthy();
  });
});

describe("Phase 5: approvals and agents", () => {
  it("approving moves an action to Decided and counts its minutes", async () => {
    renderAt("/acme/approvals");
    expect(await screen.findByText("Follow up on Bayview Vineyards (proposal)")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    const decided = await screen.findByRole("list", { name: "Decided" });
    expect(within(decided).getByText(/Approved/)).toBeTruthy();
    expect(screen.getByText("Nothing waiting. New proposals arrive after each agent run.")).toBeTruthy();
  });

  it("the agents screen shows each agent's latest run and the time saved", async () => {
    renderAt("/acme/agents");
    expect(await screen.findByText("Pipeline hygiene")).toBeTruthy();
    expect(screen.getByText(/From its rules, no model \(models are off for this deployment\)/)).toBeTruthy();
    expect(screen.getByTestId("hours-saved").textContent).toBe("0 min");
  });

  it("the owner can switch an agent off and on again", async () => {
    renderAt("/acme/agents");
    const sw = await screen.findByRole("switch", { name: "Pipeline hygiene: on" });
    expect(sw.getAttribute("aria-checked")).toBe("true");
    fireEvent.click(sw);
    const off = await screen.findByRole("switch", { name: "Pipeline hygiene: off" });
    expect(off.getAttribute("aria-checked")).toBe("false");
    fireEvent.click(off);
    expect(await screen.findByRole("switch", { name: "Pipeline hygiene: on" })).toBeTruthy();
  });

  it("a lead who tries to switch an agent sees why it was refused", async () => {
    const source = fakeSource();
    source.setAgent = async () => {
      throw new AccessDenied("Your role does not include this.");
    };
    renderAt("/acme/agents", source);
    fireEvent.click(await screen.findByRole("switch", { name: "Pipeline hygiene: on" }));
    expect((await screen.findByRole("alert")).textContent).toBe("Your role does not include this.");
  });
});

describe("How AI helps", () => {
  it("draws the loop, the connections map and the live feed from the org's agents", async () => {
    renderAt("/acme/how-ai-helps");
    expect(await screen.findByRole("img", { name: "How the Pipeline hygiene agent works: one loop" })).toBeTruthy();
    expect(screen.getByRole("img", { name: "How Scope connects to Acme Co's systems" })).toBeTruthy();
    expect(screen.getByRole("img", { name: "Live feed: what Scope's agents did today for Acme Co" })).toBeTruthy();
    // The map names the client's CRM, and the feed shows the agent's latest run.
    expect(screen.getAllByText("HubSpot").length).toBeGreaterThan(0);
    expect(screen.getAllByText(/1 follow-up proposed\./).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Save all (3 images)" })).toBeTruthy();
    expect(screen.getAllByRole("button", { name: /^Save image: / })).toHaveLength(3);
  });
});

describe("Phase 6: ask your data", () => {
  it("answers a reviewed question with the figure, the period and the query", async () => {
    renderAt("/acme/ask");
    const input = await screen.findByLabelText("Your question");
    fireEvent.change(input, { target: { value: "How much have we won this quarter?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect((await screen.findByTestId("ask-figure")).textContent).toBe("$260,900");
    expect(screen.getByText("2026-Q4 (Oct 1 to Dec 2)")).toBeTruthy();
    expect(screen.getByText(/FROM ask_deals/)).toBeTruthy();
    expect(screen.getByText(/Reviewed · no AI/)).toBeTruthy();
  });

  it("an unknown question says so and keeps the examples", async () => {
    renderAt("/acme/ask");
    fireEvent.change(await screen.findByLabelText("Your question"), { target: { value: "Who is our CEO?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText(/not one of the reviewed questions/)).toBeTruthy();
    expect(screen.getByText("Try one of these")).toBeTruthy();
    expect(screen.getByText(/AI Analyst.*off in the public demo/)).toBeTruthy();
  });
});

describe("Phase 7: Slack", () => {
  it("draws the recorded channel: personas, buttons that only work in Slack, and a threaded answer", async () => {
    renderAt("/acme/slack");
    expect(await screen.findByRole("region", { name: "#sales, as Scope posted to it" })).toBeTruthy();
    expect(screen.getByText("Scope Approvals")).toBeTruthy();
    const approve = screen.getByRole("button", { name: "Approve" }) as HTMLButtonElement;
    expect(approve.disabled).toBe(true);
    expect(screen.getByText(/No activity in 40 days & past due/)).toBeTruthy();
    const thread = screen.getByRole("list", { name: "Thread: 1 reply" });
    expect(within(thread).getByText("Scope Analyst")).toBeTruthy();
    expect(within(thread).getByText(/FROM ask_deals/)).toBeTruthy();
    expect(screen.getByText(/never reads channel history/)).toBeTruthy();
  });
});
