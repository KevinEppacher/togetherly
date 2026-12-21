import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { checkServerHealth } from "../api/health";
import { useServerHealth } from "./useServerHealth";

vi.mock("../api/health");
const check = vi.mocked(checkServerHealth);

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-01-01T10:00:00Z"));
  check.mockImplementation(() => new Promise(() => {}));
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  check.mockReset();
});

it("checks once and records the time of success without polling", async () => {
  check.mockResolvedValue({ status: "ok" });
  const { result } = renderHook(useServerHealth);
  expect(result.current.status).toBe("checking");
  expect(result.current.lastChecked).toBeNull();
  await act(async () => {});
  expect(result.current.status).toBe("online");
  expect(result.current.lastChecked).toEqual(new Date());
  expect(vi.getTimerCount()).toBe(0);
  expect(check).toHaveBeenCalledTimes(1);
});

it("timestamps failures and allows repeated retries until recovery", async () => {
  check
    .mockRejectedValueOnce(new Error())
    .mockRejectedValueOnce(new Error())
    .mockResolvedValueOnce({ status: "ok" });
  const { result } = renderHook(useServerHealth);
  await act(async () => {});
  expect(result.current.status).toBe("offline");
  expect(result.current.lastChecked).toEqual(new Date());
  for (const expected of ["offline", "online"]) {
    vi.advanceTimersByTime(1000);
    act(() => result.current.retry());
    expect(result.current.status).toBe("checking");
    expect(result.current.lastChecked).toBeNull();
    await act(async () => {});
    expect(result.current.status).toBe(expected);
    expect(result.current.lastChecked).toEqual(new Date());
    expect(vi.getTimerCount()).toBe(0);
  }
  expect(check).toHaveBeenCalledTimes(3);
});

it("aborts at eight seconds and reports a timeout even if the request never settles", () => {
  const { result } = renderHook(useServerHealth);
  const [signal] = check.mock.calls[0];
  act(() => {
    vi.advanceTimersByTime(7999);
  });
  expect(signal.aborted).toBe(false);
  expect(result.current.status).toBe("checking");
  act(() => {
    vi.advanceTimersByTime(1);
  });
  expect(signal.aborted).toBe(true);
  expect(result.current.status).toBe("offline");
  expect(result.current.lastChecked).toEqual(new Date());
  expect(vi.getTimerCount()).toBe(0);
});

it("cancels the active check and clears the deadline on unmount", () => {
  const { unmount } = renderHook(useServerHealth);
  const [signal] = check.mock.calls[0];
  unmount();
  expect(signal.aborted).toBe(true);
  expect(vi.getTimerCount()).toBe(0);
});

it("ignores an older response even when the request ignores cancellation", async () => {
  let finishFirstCheck: () => void;
  check
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          finishFirstCheck = () => resolve({ status: "ok" });
        }),
    )
    .mockRejectedValueOnce(new Error());
  const { result } = renderHook(useServerHealth);
  act(() => result.current.retry());
  await act(async () => {});
  expect(result.current.status).toBe("offline");
  expect(check.mock.calls[0][0].aborted).toBe(true);
  await act(async () => {
    finishFirstCheck();
  });
  expect(result.current.status).toBe("offline");
});

it("keeps only the active request in Strict Mode", async () => {
  check
    .mockRejectedValueOnce(new Error())
    .mockResolvedValueOnce({ status: "ok" });
  const { result } = renderHook(useServerHealth, { reactStrictMode: true });
  await act(async () => {});
  expect(check.mock.calls[0][0].aborted).toBe(true);
  expect(result.current.status).toBe("online");
  expect(vi.getTimerCount()).toBe(0);
});
