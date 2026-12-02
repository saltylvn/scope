import { describe, expect, it } from "vitest";
import { appName } from "./app-info.js";

describe("app info", () => {
  it("names the app", () => {
    expect(appName).toBe("Scope");
  });
});
