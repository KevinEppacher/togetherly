import { it, expect, vi } from "vitest";
import {
  render,
  screen,
  fireEvent,
  cleanup,
  waitFor,
} from "@testing-library/react";
import {
  setupWorkspaceTests,
  change,
  transaction,
  page,
} from "../../tests/workspace";
import en from "../i18n/locales/en.json";
import { App } from "../App";
import { SetupPage } from "./SetupPage";
import de from "../i18n/locales/de-AT.json";
setupWorkspaceTests();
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

it.each([
  "",
  "accounts",
  "import",
  "transactions",
  "history",
  "settings",
  "settlement",
  "settlements",
  "rules",
  "review",
])("opens the %s section without storage", async (section) => {
  vi.stubGlobal("localStorage", undefined);
  const base = "/households/one";
  const path = section ? base + "/" + section : base;
  openApp(path);
  const nav = await screen.findByRole("navigation");
  expect(nav.querySelector('[aria-current="page"]')?.getAttribute("href")).toBe(
    path,
  );
  expect(
    Array.from(nav.querySelectorAll("a"), (link) => link.getAttribute("href")),
  ).toEqual([
    base,
    base + "/transactions",
    base + "/review",
    base + "/settlement",
    base + "/settlements",
    base + "/rules",
    base + "/accounts",
    base + "/import",
    base + "/history",
    base + "/settings",
  ]);
  if (section === "import")
    expect((await screen.findByText(en.needAccount)).getAttribute("href")).toBe(
      base + "/accounts",
    );
  if (!section)
    expect((await screen.findByText(en.setup)).getAttribute("href")).toBe(
      "/setup",
    );
});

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
