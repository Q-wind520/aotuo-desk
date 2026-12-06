import { describe, it, expect } from "vitest";
import { partitionFor } from "../../electron/accounts";

describe("partitionFor", () => {
  it("isolates accounts by id", () => {
    expect(partitionFor("a1")).toBe("persist:acct-a1");
    expect(partitionFor("a1")).not.toBe(partitionFor("a2"));
  });
});
