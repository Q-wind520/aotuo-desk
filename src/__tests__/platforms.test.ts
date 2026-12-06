import { describe, it, expect } from "vitest";
import { canStart, PLATFORMS } from "../lib/platforms";

describe("canStart", () => {
  const base = { apiKeyReady: true, platformId: "qingline", accountId: "a1", link: "https://x" };
  it("requires all four prerequisites", () => {
    expect(canStart(base)).toBe(true);
    expect(canStart({ ...base, apiKeyReady: false })).toBe(false);
    expect(canStart({ ...base, platformId: "" })).toBe(false);
    expect(canStart({ ...base, accountId: "" })).toBe(false);
    expect(canStart({ ...base, link: "  " })).toBe(false);
  });
  it("lists supported platforms first and custom last", () => {
    expect(PLATFORMS[0].id).toBe("qingline");
    expect(PLATFORMS[PLATFORMS.length - 1].id).toBe("custom");
  });
});
