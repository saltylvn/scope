import { describe, expect, it } from "vitest";

import type { AgentInfo, ProposedAction } from "../data/types";
import { feedEvents, loopSteps, wrap } from "./AiVisuals";

const agent = (over: Partial<AgentInfo>): AgentInfo => ({
  id: "a",
  name: "A",
  persona: "",
  purpose: "",
  trigger: "Every morning at 6:30",
  mode: "rules",
  autonomy: "act_with_approval",
  model_tier: "small",
  enabled: true,
  minutes_saved_per_action: 5,
  latest_run: { outcome: "rules", text: "2 flagged.", reason: "", proposals: 2, cost_usd: 0 },
  ...over,
});
const action = (over: Partial<ProposedAction>): ProposedAction => ({
  id: "x",
  kind: "create_task",
  target: { type: "deal", id: "d", name: "D" },
  title: "Call D",
  preview: "",
  reason: "",
  agent_id: "a",
  minutes_saved: 5,
  ...over,
});

describe("AI visuals", () => {
  it("wraps text on spaces", () => {
    expect(wrap("one two three four", 9)).toEqual(["one two", "three", "four"]);
  });

  it("a rules agent's loop says no AI is used; a model agent's says it thinks", () => {
    expect(loopSteps(agent({}), "HubSpot")[2]!.title).toBe("Applies your rules");
    expect(loopSteps(agent({ mode: "agent" }), "HubSpot")[2]!.title).toBe("Thinks");
    expect(loopSteps(agent({}), "HubSpot")[1]!.detail).toContain("HubSpot");
  });

  it("the feed is in time order, skips switched-off agents and ends with decisions", () => {
    const events = feedEvents(
      [
        agent({ id: "late", name: "Late", trigger: "Weekday mornings at 8:15" }),
        agent({ id: "early", name: "Early", trigger: "Every morning at 6:30" }),
        agent({ id: "off", name: "Off", enabled: false }),
      ],
      [action({ agent_id: "early", title: "Call E" })],
      [action({ id: "y", agent_id: "late", title: "Call L", status: "approved" })],
    );
    expect(events.map((e) => e.agent)).toEqual(["Early", "Late", "You"]);
    expect(events[0]!.time).toBe("6:30 am");
    expect(events[0]!.detail).toContain("Call E");
    expect(events[2]!.text).toBe("Approved: Call L");
  });
});
