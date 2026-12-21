import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  act,
} from "@testing-library/react";
import { selectLanguage } from "./i18n";
import en from "./i18n/locales/en.json";
import de from "./i18n/locales/de-AT.json";
import { minorUnits, money } from "./i18n/financial";
import { App } from "./App";
import { SetupPage } from "./pages/SetupPage";
import { ImportPage } from "./pages/ImportPage";
import { TransactionsPage } from "./pages/TransactionsPage";
import { AccountsPage } from "./pages/AccountsPage";
import type { Workspace } from "./api/finance";

const workspace: Workspace = {
  householdId: "one",
  base: "households/one",
  members: [{ id: "owner", display_name: "Test", preferred_locale: "en" }],
  accounts: [
    {
      id: "a",
      bank_provider: "raiffeisen",
      display_name: "Synthetic",
      iban: null,
      is_active: true,
      owner_id: "owner",
    },
  ],
};
const transaction = {
  id: "t",
  account_id: "a",
  description: "Überweisung",
  counterparty_name: null,
  category_id: null,
  booking_date: "2026-09-01",
  amount_minor: "-9223372036854775808",
  currency: "EUR",
};
const page = { items: [transaction], total: 42 };
function change(input: HTMLElement, value: string) {
  fireEvent.change(input, { target: { value } });
}
beforeEach(() => {
  vi.stubGlobal("localStorage", jsdom.window.localStorage);
  selectLanguage("en");
});
afterEach(() => {
  cleanup();
  jsdom.window.localStorage.clear();
  window.history.replaceState(null, "", "/");
  vi.unstubAllGlobals();
});

it("submits a household and two language preferences together", async () => {
  const select = vi.fn();
  const request = vi
    .fn()
    .mockResolvedValue(Response.json({ id: "one", name: "Test" }));
  vi.stubGlobal("fetch", request);
  render(<SetupPage select={select} />);
  change(screen.getByLabelText(en.householdName), "Test");
  screen
    .getAllByLabelText(en.display)
    .forEach((input, index) => change(input, "Member " + index));
  change(screen.getAllByLabelText(en.preference)[1], "de-AT");
  fireEvent.click(screen.getByText(en.create));
  await waitFor(() => expect(select).toHaveBeenCalledWith("one"));
  expect(
    JSON.parse(request.mock.calls[0][1].body).members[1].preferred_locale,
  ).toBe("de-AT");
});

it("opens history directly in the URL household and translates navigation", async () => {
  window.localStorage.setItem("togetherly.household", "other");
  window.history.replaceState(null, "", "/households/one/history");
  const request = vi.fn(async (url: string) =>
    Response.json(
      url.endsWith("households")
        ? [
            { id: "other", name: "Other" },
            { id: "one", name: "Selected" },
          ]
        : [],
    ),
  );
  vi.stubGlobal("fetch", request);
  render(<App />);
  await screen.findByText(en.noHistory);
  expect(request).toHaveBeenCalledWith(
    "/api/households/one/imports",
    expect.anything(),
  );
  expect(
    screen.getByRole("link", { name: en.transactions }).getAttribute("href"),
  ).toBe("/households/one/transactions");
  change(screen.getByLabelText(en.language), "de-AT");
  await screen.findByText(de.noHistory);
});

it("submits the selected owner and shows a localized account conflict", async () => {
  const request = vi
    .fn()
    .mockResolvedValue(
      Response.json({ detail: "duplicate_iban" }, { status: 409 }),
    );
  vi.stubGlobal("fetch", request);
  render(<AccountsPage {...workspace} />);
  change(screen.getByLabelText(en.display), "Checking");
  fireEvent.click(screen.getByText(en.save));
  await screen.findByText(en.duplicate_iban);
  expect(JSON.parse(request.mock.calls[0][1].body)).toMatchObject({
    display_name: "Checking",
    owner_id: "owner",
    bank_provider: "george",
  });
});

it.each([
  "imported",
  "already_imported",
  "review_required",
  "rejected",
] as const)("confirms original bytes and displays %s", async (outcome) => {
  const request = vi.fn().mockResolvedValue(
    Response.json(
      {
        outcome,
        total_count: 1,
        imported_count: outcome === "imported" ? 1 : 0,
        duplicate_count: 0,
        ambiguous_count: 0,
        missing_count: 0,
        invalid_count: 0,
        first_booking_date: null,
        last_booking_date: null,
        batch_id: outcome === "imported" ? "batch&1" : null,
        verification: "unverified",
        warnings: [],
        errors: [],
      },
      { status: outcome === "rejected" ? 422 : 200 },
    ),
  );
  vi.stubGlobal("fetch", request);
  render(<ImportPage {...workspace} />);
  change(screen.getByRole("combobox"), "a");
  const file = new File(["synthetic"], "test.csv");
  fireEvent.change(screen.getByLabelText(en.file), {
    target: { files: [file] },
  });
  screen.getByText(en.ownership_unverified);
  expect(screen.getByText(en.confirm).hasAttribute("disabled")).toBe(true);
  expect(screen.queryByLabelText(en.start)).toBeNull();
  fireEvent.click(screen.getByLabelText(en.complete));
  change(screen.getByLabelText(en.start), "2026-09-02");
  change(screen.getByLabelText(en.end), "2026-09-01");
  fireEvent.click(screen.getByLabelText(/I confirm/));
  fireEvent.click(screen.getByText(en.confirm));
  await screen.findByText(en.invalid_coverage);
  expect(request).not.toHaveBeenCalled();
  change(screen.getByLabelText(en.end), "2026-09-30");
  fireEvent.click(screen.getByText(en.confirm));
  await screen.findByText(en[outcome]);
  if (outcome === "imported")
    expect(screen.getByText(en.viewBatch).getAttribute("href")).toBe(
      "/households/one/transactions?batch_id=batch%261",
    );
  expect(request.mock.calls[0][1].body).toBe(file);
  expect(request.mock.calls[0][0]).toContain("coverage_end=2026-09-30");
});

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
              source_timestamp: null,
              counterparty_iban: null,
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
  fireEvent.click(screen.getByText(en.close));
  fireEvent.click(screen.getByText(en.next));
  await screen.findByText(transaction.description);
  expect(request.mock.calls.at(-1)?.[0]).toContain("page=2");
  fireEvent.click(screen.getByRole("button", { name: /Amount/ }));
  await screen.findByText(transaction.description);
  expect(request.mock.calls.at(-1)?.[0]).toContain("sort=amount");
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

function openApp(path: string) {
  window.history.replaceState(null, "", path);
  const request = vi.fn(async (url: string) => {
    if (url === "/api/households")
      return Response.json([
        { id: "other", name: "Other" },
        { id: "one", name: "Selected" },
      ]);
    if (url === "/api/health") return Response.json({ status: "ok" });
    if (url.includes("/transactions")) return Response.json(page);
    return Response.json([]);
  });
  vi.stubGlobal("fetch", request);
  render(<App />);
  return request;
}

it("uses the preference only at entry and stays in the URL household after another tab changes it", async () => {
  window.localStorage.setItem("togetherly.household", "one");
  openApp("/");
  await screen.findByText(en.members);
  expect(window.location.pathname).toBe("/households/one");
  window.localStorage.setItem("togetherly.household", "other");
  change(screen.getByLabelText(en.language), "de-AT");
  await screen.findByText(de.members);
  expect(screen.getByLabelText<HTMLSelectElement>(de.household).value).toBe(
    "one",
  );
  cleanup();
  render(<App />);
  await screen.findByText(de.members);
  expect(screen.getByLabelText<HTMLSelectElement>(de.household).value).toBe(
    "one",
  );
  expect(window.localStorage.getItem("togetherly.household")).toBe("other");
});

it.each(["", "accounts", "import", "transactions", "history"])(
  "opens the %s section without storage",
  async (section) => {
    vi.stubGlobal("localStorage", undefined);
    const base = "/households/one";
    const path = section ? base + "/" + section : base;
    openApp(path);
    const nav = await screen.findByRole("navigation");
    expect(
      nav.querySelector('[aria-current="page"]')?.getAttribute("href"),
    ).toBe(path);
    expect(
      Array.from(nav.querySelectorAll("a"), (link) =>
        link.getAttribute("href"),
      ),
    ).toEqual([
      base,
      base + "/accounts",
      base + "/import",
      base + "/transactions",
      base + "/history",
    ]);
    if (section === "import")
      expect(
        (await screen.findByText(en.needAccount)).getAttribute("href"),
      ).toBe(base + "/accounts");
    if (!section)
      expect((await screen.findByText(en.setup)).getAttribute("href")).toBe(
        "/setup",
      );
  },
);

it.each([
  "/households/missing/history",
  "/households/%ZZ",
  "/households//accounts",
])("rejects %s without loading a different household", async (path) => {
  window.localStorage.setItem("togetherly.household", "one");
  const request = openApp(path);
  await screen.findByText(en.invalidHousehold);
  change(screen.getByLabelText(en.language), "de-AT");
  await screen.findByText(de.invalidHousehold);
  expect(request).toHaveBeenCalledTimes(1);
  expect(window.location.pathname).toBe(path);
});

it("opens setup independently of existing households", async () => {
  const request = openApp("/setup");
  await screen.findByLabelText(en.householdName);
  expect(request).toHaveBeenCalledTimes(1);
});

it.each(["", "?batch_id=batch%26one"])(
  "keeps the household when applying and resetting transaction filters with query '%s'",
  async (query) => {
    const path = "/households/one/transactions";
    openApp(path + query);
    await screen.findByText(transaction.description);
    change(screen.getByLabelText(en.search), "test");
    fireEvent.click(screen.getByText(en.apply));
    await screen.findByText(transaction.description);
    expect(window.location.pathname).toBe(path);
    expect(window.location.search).toBe(query);

    fireEvent.click(screen.getByText(en.reset));
    await screen.findByText(transaction.description);
    expect(window.location.pathname).toBe(path);
    expect(window.location.search).toBe("");
    expect(screen.queryByText(en.batchFilter)).toBeNull();
  },
);

it("reloads the same household after filtering despite a different saved preference", async () => {
  window.localStorage.setItem("togetherly.household", "other");
  openApp("/households/one/transactions");
  change(await screen.findByLabelText(en.search), "test");
  fireEvent.click(screen.getByText(en.apply));
  await screen.findByText(transaction.description);

  cleanup();
  render(<App />);
  await screen.findByText(transaction.description);
  expect(screen.getByLabelText<HTMLSelectElement>(en.household).value).toBe(
    "one",
  );
});
