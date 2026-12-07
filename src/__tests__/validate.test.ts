import { describe, it, expect } from "vitest";
import { linkError, normalizeUrl } from "../lib/validate";

const qingline = { id: "qingline", name: "清览题库", entry: "https://app.qingline.net/", supported: true };

describe("linkError", () => {
  it("accepts platform urls and rejects mismatches", () => {
    expect(linkError("https://app.qingline.net/student/wait?exam_id=1", qingline)).toBeNull();
    expect(linkError("app.qingline.net/x", qingline)).toBeNull();
    expect(linkError("bing.com", qingline)).toContain("不是");
    expect(linkError("not a url", qingline)).toBeNull();
    expect(linkError("最新的作业", qingline)).toBeNull();
    expect(linkError("ftp://x", qingline)).toContain("http");
    expect(linkError("https://app.qingline.net/login?redirect=%2Fstudent", qingline)).toContain("登录页");
  });
  it("normalizes missing schemes", () => {
    expect(normalizeUrl("bing.com")).toBe("https://bing.com");
    expect(normalizeUrl("https://a.b/c")).toBe("https://a.b/c");
  });
});
