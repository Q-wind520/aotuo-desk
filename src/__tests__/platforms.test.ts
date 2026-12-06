import { describe, it, expect } from "vitest";
import { accountNameError, canStart, PLATFORMS } from "../lib/platforms";

describe("canStart", () => {
  const base = { apiKeyReady: true, platformId: "qingline", accountId: "a1", link: "https://x" };
  it("requires all four prerequisites", () => {
    expect(canStart(base)).toBe(true);
    expect(canStart({ ...base, apiKeyReady: false })).toBe(false);
    expect(canStart({ ...base, platformId: "" })).toBe(false);
    expect(canStart({ ...base, accountId: "" })).toBe(false);
    expect(canStart({ ...base, link: "  " })).toBe(false);
  });
  it("does not hardcode a custom platform placeholder", () => {
    expect(PLATFORMS[0].id).toBe("qingline");
    expect(PLATFORMS.some((platform) => platform.id === "custom")).toBe(false);
  });
});


describe("accountNameError", () => {
  const existing = [{ name: "示例用户", platform: "qingline" }];
  it("rejects empty and duplicate names", () => {
    expect(accountNameError("  ", existing, "qingline")).toContain("请输入");
    expect(accountNameError("示例用户", existing, "qingline")).toContain("同名");
    expect(accountNameError("示例用户", existing, "yuketang")).toBeNull();
    expect(accountNameError("新账号", existing, "qingline")).toBeNull();
  });
});
