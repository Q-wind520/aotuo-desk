import { describe, it, expect, vi } from "vitest";
import { createApi } from "../api";

describe("tasks api", () => {
  it("posts a new task with the token", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ id: 1 }) });
    vi.stubGlobal("fetch", fetchMock);
    await createApi("http://127.0.0.1:1", "tok").createTask({ account_id: "a", url: "u", mode: "confirm" });
    expect(fetchMock.mock.calls[0][0]).toContain("/tasks");
    expect(fetchMock.mock.calls[0][1].headers["X-Sidecar-Token"]).toBe("tok");
  });
});
