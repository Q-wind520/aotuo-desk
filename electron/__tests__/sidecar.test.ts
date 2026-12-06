import { describe, it, expect } from "vitest";
import { parseHandshake } from "../sidecar";

describe("parseHandshake", () => {
  it("parses the handshake json line", () => {
    expect(parseHandshake('{"port":1234,"token":"abc"}')).toEqual({ port: 1234, token: "abc" });
  });
  it("rejects malformed lines", () => {
    expect(() => parseHandshake("hello")).toThrow();
  });
});
