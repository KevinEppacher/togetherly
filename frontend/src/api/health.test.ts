import { afterEach, expect, it, vi } from "vitest";
import { checkServerHealth } from "./health";

afterEach(() => {
  vi.unstubAllGlobals();
});

it("checks the local endpoint with no cache and the caller's signal", async () => {
  const request = vi.fn().mockResolvedValue(Response.json({ status: "ok" }));
  vi.stubGlobal("fetch", request);
  const { signal } = new AbortController();
  await expect(checkServerHealth(signal)).resolves.toEqual({ status: "ok" });
  expect(request).toHaveBeenCalledWith("/api/health", {
    signal,
    cache: "no-store",
  });
});

it("rejects unsuccessful HTTP responses even if the body looks healthy", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json({ status: "ok" }, { status: 503 }),
  );
  await expect(checkServerHealth(new AbortController().signal)).rejects.toThrow(
    "503",
  );
});

it("propagates network errors", async () => {
  const failure = new TypeError("Network unavailable");
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(failure));
  await expect(checkServerHealth(new AbortController().signal)).rejects.toBe(
    failure,
  );
});

it("propagates cancellation", async () => {
  vi.stubGlobal(
    "fetch",
    (_url: string, { signal }: RequestInit) =>
      new Promise((_resolve, reject) =>
        signal?.addEventListener("abort", () => reject(signal.reason)),
      ),
  );
  const controller = new AbortController();
  const request = checkServerHealth(controller.signal);
  controller.abort();
  await expect(request).rejects.toMatchObject({ name: "AbortError" });
});

it("rejects malformed JSON", async () => {
  vi.stubGlobal("fetch", async () => new Response("{"));
  await expect(checkServerHealth(new AbortController().signal)).rejects.toThrow(
    SyntaxError,
  );
});

it.each([null, "ok", [], {}, { status: false }, { status: "unknown" }])(
  "rejects invalid health data %j",
  async (payload) => {
    vi.stubGlobal("fetch", async () => Response.json(payload));
    await expect(
      checkServerHealth(new AbortController().signal),
    ).rejects.toThrow("Invalid health response");
  },
);
