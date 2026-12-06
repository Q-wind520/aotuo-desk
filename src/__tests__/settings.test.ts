import { describe, it, expect, vi } from "vitest";
import { createApi } from "../api";

describe("api", () => {
  it("sends the sidecar token header", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({}) });
    vi.stubGlobal("fetch", fetchMock);
    await createApi("http://127.0.0.1:1", "tok").getSettings();
    expect(fetchMock.mock.calls[0][1].headers["X-Sidecar-Token"]).toBe("tok");
  });
});
