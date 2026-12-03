import { describe, expect, it } from "vitest";

import { columnKind, columnLabel, formatBusinessHours, formatCell, formatDate, formatMetric } from "./format";

describe("formatMetric", () => {
  it("formats each unit", () => {
    expect(formatMetric("usd", 260900)).toBe("$260,900");
    expect(formatMetric("usd", 260900, true)).toBe("$260.9K");
    expect(formatMetric("usd", 950, true)).toBe("$950");
    expect(formatMetric("percent", 0.8479)).toBe("84.8%");
    expect(formatMetric("percent", 0.5)).toBe("50%");
    expect(formatMetric("minutes", 39)).toBe("39 min");
    expect(formatMetric("minutes", 90)).toBe("1.5 h");
    expect(formatMetric("minutes", 60 * 72)).toBe("3 days");
    expect(formatMetric("count", 5)).toBe("5");
  });

  it("shows a dash for a missing value", () => {
    expect(formatMetric("usd", null)).toBe("—");
    expect(formatMetric("count", undefined)).toBe("—");
  });
});

describe("columns", () => {
  it("labels and kinds come from mart naming rules", () => {
    expect(columnLabel("days_since_touch")).toBe("Days since touch");
    expect(columnKind("amount", 1)).toBe("usd");
    expect(columnKind("renewal_amount", 1)).toBe("usd");
    expect(columnKind("win_rate", 0.3)).toBe("percent");
    expect(columnKind("closed_at", "2026-01-01T00:00:00.000Z")).toBe("datetime");
    expect(columnKind("close_date", "2026-01-01")).toBe("date");
    expect(columnKind("is_stale", true)).toBe("boolean");
    expect(columnKind("reasons", ["a"])).toBe("list");
    expect(columnKind("stage", "proposal")).toBe("text");
  });

  it("dates are shown in UTC, the marts' time zone", () => {
    expect(formatDate("2026-12-02")).toBe("Dec 2, 2026");
    expect(formatCell("list", ["a", "b"])).toBe("a; b");
    expect(formatCell("text", "closed_won")).toBe("closed won");
  });
});

describe("formatBusinessHours", () => {
  it("collapses runs of days and prints a 24-hour clock", () => {
    expect(formatBusinessHours([1, 2, 3, 4, 5], 540, 1020)).toBe("Mon–Fri, 9:00–17:00");
    expect(formatBusinessHours([6, 1, 2], 450, 990)).toBe("Mon, Tue, Sat, 7:30–16:30");
  });
});
