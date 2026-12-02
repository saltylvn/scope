import { DateDay, Field, Int64, List, TimestampMicrosecond, Utf8, vectorFromArray } from "apache-arrow";
import { describe, expect, it } from "vitest";

import { cell } from "./normalize";

describe("cell", () => {
  it("makes Arrow values plain", () => {
    expect(cell(new Int64(), 5n)).toBe(5);
    expect(cell(new TimestampMicrosecond(), Date.UTC(2026, 11, 1, 3, 21, 22))).toBe("2026-12-01T03:21:22.000Z");
    expect(cell(new DateDay(), Date.UTC(2027, 2, 1))).toBe("2027-03-01");
    expect(cell(new List(new Field("item", new Utf8())), vectorFromArray(["a", "b"]))).toEqual(["a", "b"]);
    expect(cell(new Utf8(), null)).toBeNull();
  });
});

