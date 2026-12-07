import { describe, expect, it } from "vitest";
import { hasStartTarget, resolveTaskTarget } from "../lib/target";
import { isUrlLike } from "../lib/target";

const qingline = {
  id: "qingline",
  name: "清览题库",
  entry: "https://app.qingline.net/",
  console: "https://app.qingline.net/student",
  supported: true,
};

describe("resolveTaskTarget", () => {
  it("keeps a real URL as the start page", () => {
    const target = resolveTaskTarget("https://app.qingline.net/student/wait?exam_id=1", qingline);
    expect(target.startUrl).toBe("https://app.qingline.net/student/wait?exam_id=1");
    expect(target.fuzzy).toBe(false);
  });

  it("starts fuzzy goals at the platform console", () => {
    const target = resolveTaskTarget("计算机网络 最近一次作业", qingline);
    expect(target.startUrl).toBe("https://app.qingline.net/student");
    expect(target.goal).toBe("计算机网络 最近一次作业");
    expect(target.fuzzy).toBe(true);
  });

  it("treats domain-like input as a URL", () => {
    expect(isUrlLike("app.qingline.net/x")).toBe(true);
    expect(isUrlLike("最新的")).toBe(false);
    expect(resolveTaskTarget("app.qingline.net/x", qingline).fuzzy).toBe(false);
  });

  it("returns an empty start url when the platform has no console", () => {
    const empty = { ...qingline, entry: "", console: "" };
    const target = resolveTaskTarget("最新的", empty);
    expect(target.startUrl).toBe("");
    expect(hasStartTarget(target)).toBe(false);
  });
});
