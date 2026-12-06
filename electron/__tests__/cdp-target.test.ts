import { describe, it, expect } from "vitest";
import { findTarget, type CdpTarget } from "../cdp-target";

const targets: CdpTarget[] = [
  { id: "1", type: "page", url: "file:///console/index.html", webSocketDebuggerUrl: "ws://1" },
  { id: "2", type: "page", url: "https://app.qingline.net/student/examing?exam_id=1", webSocketDebuggerUrl: "ws://2" },
];

describe("findTarget", () => {
  it("matches exact or prefix urls", () => {
    expect(findTarget(targets, "https://app.qingline.net/student/examing?exam_id=1")?.id).toBe("2");
    expect(findTarget(targets, "https://app.qingline.net/student/examing")?.id).toBe("2");
    expect(findTarget(targets, "https://nope")).toBeUndefined();
  });
});
