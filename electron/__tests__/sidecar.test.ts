import { spawn } from "node:child_process";
import { describe, it, expect } from "vitest";
import { parseHandshake, terminateChild } from "../sidecar";

describe("parseHandshake", () => {
  it("parses the handshake json line", () => {
    expect(parseHandshake('{"port":1234,"token":"abc"}')).toEqual({ port: 1234, token: "abc" });
  });
  it("rejects malformed lines", () => {
    expect(() => parseHandshake("hello")).toThrow();
  });
  it("rejects out-of-range or fractional ports", () => {
    expect(() => parseHandshake('{"port":70000,"token":"x"}')).toThrow();
    expect(() => parseHandshake('{"port":1.5,"token":"x"}')).toThrow();
  });
});

describe("terminateChild", () => {
  it("kills a child that ignores SIGTERM", async () => {
    const child = spawn(process.execPath, ["-e", "process.on('SIGTERM',()=>{});setInterval(()=>{},1000)"], {
      stdio: "ignore",
    });
    await new Promise((resolve) => child.once("spawn", resolve));
    await terminateChild(child, 100);
    expect(child.exitCode !== null || child.signalCode !== null).toBe(true);
  });
});
