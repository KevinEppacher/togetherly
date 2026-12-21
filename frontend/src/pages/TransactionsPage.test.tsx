import { it, expect, vi } from "vitest";
import { render, screen, fireEvent, act } from "@testing-library/react";
import {
  setupWorkspaceTests,
  change,
  workspace,
  transaction,
  page,
} from "../../tests/workspace";
import en from "../i18n/locales/en.json";
import { TransactionsPage } from "./TransactionsPage";
import { minorUnits, money } from "../i18n/financial";
setupWorkspaceTests();
it("retains cent precision in both languages and validates filters", () => {
  expect(money("en", transaction.amount_minor, "EUR")).toContain(
    "92,233,720,368,547,758.08",
  );
  expect(money("de-AT", "-1", "EUR")).toMatch(/-.*0,01/);
  expect(minorUnits("92233720368547758,08")).toBe("9223372036854775808");
  expect(minorUnits("1.234")).toBeNull();
});

it("shows transaction details and sends sorting, pagination and search to the server", async () => {
  const request = vi.fn(async (url: string) =>
    Response.json(
      url.endsWith("/categories")
        ? []
        : url.endsWith("/t")
          ? {
              ...transaction,
              secondary_date: "2026-08-31",
              source_timestamp: "2026-09-01T10:15:30",
              counterparty_iban: "AT000000000000000001",
              import_batch_id: "batch-id",
            }
          : page,
    ),
  );
  vi.stubGlobal("fetch", request);
  render(<TransactionsPage {...workspace} />);
  screen.getByText(en.loading);
  await screen.findByText(transaction.description);
  fireEvent.click(screen.getByRole("button", { name: /Transaction details/ }));
  await screen.findByText("batch-id");
  expect(screen.getByText(en.viewBatch).getAttribute("href")).toBe(
    "/households/one/transactions?batch_id=batch-id",
  );
  screen.getByText(en.secondary);
  screen.getByRole("dialog", { name: en.details });
  screen.getByText("2026-09-01 10:15:30");
  screen.getByText("AT000000000000000001");
  fireEvent.click(screen.getByText(en.close));
  fireEvent.click(screen.getByText(en.next));
  await screen.findByText(transaction.description);
  expect(request.mock.calls.at(-1)?.[0]).toContain("page=2");
  fireEvent.click(screen.getByRole("button", { name: /Amount/ }));
  await screen.findByText(transaction.description);
  expect(request.mock.calls.at(-1)?.[0]).toContain("sort=amount");
  expect(request.mock.calls.at(-1)?.[0]).toContain("order=asc&page=1");
  fireEvent.click(screen.getByRole("button", { name: /Amount/ }));
  await screen.findByText(transaction.description);
  expect(request.mock.calls.at(-1)?.[0]).toContain("order=desc&page=1");
  change(screen.getByLabelText(en.search), "test");
  fireEvent.click(screen.getByText(en.apply));
  await screen.findByText(transaction.description);
  expect(request.mock.calls.at(-1)?.[0]).toContain("q=test");
});

it("ignores late responses after the search changes and handles failures", async () => {
  let resolveStale!: (response: Response) => void;
  const stale = new Promise<Response>((resolve) => {
    resolveStale = resolve;
  });
  const request = vi.fn((url: string, options: RequestInit) => {
    if (options.signal?.aborted) throw Error();
    return url.endsWith("/categories")
      ? Promise.resolve(Response.json([]))
      : url.includes("q=new")
        ? Promise.resolve(Response.json({ items: [], total: 0 }))
        : url.includes("q=bad")
          ? Promise.reject(Error())
          : stale;
  });
  vi.stubGlobal("fetch", request);
  render(<TransactionsPage {...workspace} />);
  change(screen.getByLabelText(en.search), "new");
  fireEvent.click(screen.getByText(en.apply));
  await screen.findByText(en.empty);
  expect(
    request.mock.calls.find(([url]) => url.includes("transactions"))?.[1].signal
      ?.aborted,
  ).toBe(true);
  await act(async () => resolveStale(Response.json(page)));
  screen.getByText(en.empty);
  change(screen.getByLabelText(en.search), "bad");
  fireEvent.click(screen.getByText(en.apply));
  await screen.findByText(en.failure);
});
