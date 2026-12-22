import { RulesPage } from "./RulesPage";
import { spending, memberExpenses } from "../domain/workspace";
import { SettlementHistory } from "./SettlementHistory";
import { it, expect, vi } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { setupWorkspaceTests, workspace, change } from "../../tests/workspace";
import { ReviewPage } from "./ReviewPage";
import { ReportPage } from "./ReportPage";
import { selectLanguage } from "../i18n";
import en from "../i18n/locales/en.json";
import de from "../i18n/locales/de-AT.json";
import type { Expense, Report, Snapshot } from "../api/expenses";
import { getReport } from "../api/expenses";
import { filterReview, periodFromUrl } from "../domain/expenses";
import { RuleEditor } from "../components/expenses/RuleEditor";

setupWorkspaceTests();
const data = {
  ...workspace,
  members: [
    ...workspace.members,
    { id: "second", display_name: "Other", preferred_locale: "en" },
  ],
};
const categories = [
  { id: "g", name: "groceries", system_key: "groceries", is_active: true },
];
const booking: Expense = {
  id: "one",
  payer: "owner",
  account: "a",
  bank: "Example",
  day: "2026-09-01",
  description: "Original purpose",
  counterparty: "Synthetic",
  amount: "-1001",
  category: "g",
  name: "groceries",
  system: "groceries",
  category_source: "automatic",
  allocation: "unresolved",
  allocation_source: "unresolved",
  status: "unresolved",
  refund_of: null,
  original_payer: null,
  original_source: null,
  original_day: null,
  original_amount: null,
  refundable_before: null,
  shares: {},
  conflicts: [],
};
const small = {
  ...booking,
  id: "two",
  description: "Small",
  amount: "-999",
  status: "below",
};
const period = { start: "2026-09-01", end: "2026-09-30" };
const report: Report = {
  ...period,
  version: "version",
  members: [
    {
      id: "owner",
      name: "Alex",
      paid: "74000",
      share: "50000",
      balance: "24000",
    },
    {
      id: "second",
      name: "Robin",
      paid: "24000",
      share: "48000",
      balance: "-24000",
    },
  ],
  minimum: "1000",
  lines: [booking, small],
  coverage: [],
  ranking: [],
  gross: "100000",
  included: "98000",
  joint: "80000",
  personal: "18000",
  below: "999",
  excluded: "0",
  unresolved: "1001",
  pending: 1,
  provisional: true,
  debtor: "second",
  creditor: "owner",
  reimbursement: "24000",
};
const snapshot: Snapshot = {
  id: "saved",
  created: "2026-10-01T10:00:00Z",
  previous: null,
  settled_at: null,
  status: "provisional",
  report,
};

it("filters exact amounts and separates threshold exclusions from review", () => {
  const rows = [booking, small];
  expect(filterReview(rows, new URLSearchParams())).toEqual([booking]);
  expect(
    filterReview(rows, new URLSearchParams("status=below&max_minor=9,99")),
  ).toEqual([small]);
  expect(
    filterReview(rows, new URLSearchParams("status=all&start=2026-09-02")),
  ).toEqual([]);
  expect(filterReview(rows, new URLSearchParams("min_minor=1.111"))).toBeNull();
  expect(filterReview(rows, new URLSearchParams("payer=second"))).toEqual([]);
  expect(
    filterReview(
      rows,
      new URLSearchParams("status=excluded&gross=1&category=g&account=a"),
    ),
  ).toEqual([small]);
});

it("selects leap months and accepts custom inclusive dates", () => {
  window.history.replaceState(null, "", "?month=2024-02");
  expect(periodFromUrl()).toEqual({ start: "2024-02-01", end: "2024-02-29" });
  window.history.replaceState(null, "", "?start=2026-09-01&end=2026-09-30");
  expect(periodFromUrl()).toEqual(period);
});

it("validates the financial response before showing balances", () => {
  const { decode } = getReport(data.base, period);
  expect(decode(report)).toEqual(report);
  expect(() => decode({ ...report, reimbursement: 24000 })).toThrow(
    "unexpected_response",
  );
});

it("submits a bulk decision only for selected eligible bookings", async () => {
  const request = vi.fn(async (url: string, options: RequestInit) => {
    if (options.method === "POST")
      return Response.json({ detail: "invalid_input" }, { status: 422 });
    if (url.endsWith("/categories")) return Response.json(categories);
    if (url.endsWith("/minimum")) return Response.json({ minimum: "1000" });
    return Response.json([
      booking,
      small,
      { ...booking, id: "three", description: "Another" },
    ]);
  });
  vi.stubGlobal("fetch", request);
  render(<ReviewPage data={data} />);
  await screen.findByText(booking.description);
  expect(screen.queryByText("Small")).toBeNull();
  fireEvent.click(screen.getByLabelText(/Select all/));
  change(screen.getByLabelText(en.allocation), "second");
  fireEvent.click(screen.getByRole("button", { name: /Apply once/ }));
  await screen.findByText(en.invalid_input);
  const [url, options] = request.mock.calls.at(-1)!;
  expect(url).toBe("/api/households/one/decisions");
  expect(JSON.parse(String(options.body))).toEqual({
    ids: ["one", "three"],
    allocation: "second",
  });
});

it("prefills a keyword rule, permits editing and previews without saving", async () => {
  const request = vi.fn(async (url: string, options: RequestInit) =>
    options.method !== "POST" && url.includes("rules?")
      ? Response.json([])
      : Response.json([
          {
            ...booking,
            evaluation: "wouldApply",
            duplicate_of: null,
            description_hit: "",
            counterparty_hit: "Synthetic",
          },
        ]),
  );
  vi.stubGlobal("fetch", request);
  render(
    <RuleEditor
      data={data}
      categories={categories}
      source={booking}
      close={vi.fn()}
    />,
  );
  expect(screen.getByLabelText<HTMLInputElement>(en.pattern).value).toBe(
    "Synthetic",
  );
  change(screen.getByLabelText(en.pattern), "Adjusted");
  fireEvent.click(screen.getByText(en.preview));
  await waitFor(() => expect(request).toHaveBeenCalledTimes(2));
  await screen.findByText(/Matching transactions/);
  expect(request.mock.calls[1][0]).toBe("/api/households/one/rules/preview");
  expect(JSON.parse(String(request.mock.calls[1][1].body))).toMatchObject({
    pattern: "Adjusted",
    mode: "contains",
    allocation: "unresolved",
    field: "both",
    category_id: "g",
  });
});

it.each(["en", "de-AT"] as const)(
  "shows frozen names, localized categories and provisional status in %s",
  async (lang) => {
    selectLanguage(lang);
    const strings = lang === "en" ? en : de;
    window.history.replaceState(null, "", "?id=saved");
    const request = vi.fn(async () => Response.json([snapshot]));
    vi.stubGlobal("fetch", request);
    render(<SettlementHistory data={data} />);
    await screen.findByText(strings.provisional);
    screen.getByText(lang === "en" ? /Robin owes Alex/ : /Robin schuldet Alex/);
    expect(screen.getAllByText(strings.catalog.groceries)).toHaveLength(2);
    expect(screen.queryByText(strings.markSettled)).toBeNull();
    expect(request).toHaveBeenCalledOnce();
  },
);

it("requires explicit acknowledgement of incomplete coverage and overlaps", async () => {
  vi.stubGlobal("fetch", async (url: string) =>
    Response.json(
      url.endsWith("settlements")
        ? [{ ...snapshot, report: { ...report, start: "2026-08-31" } }]
        : report,
    ),
  );
  window.history.replaceState(null, "", "?month=2026-09");
  render(<ReportPage data={data} dashboard={false} />);
  await screen.findByText(en.saveSettlement);
  for (const key of ["acceptProvisional", "overlapWarning"] as const) {
    expect(screen.getByLabelText<HTMLInputElement>(en[key]).required).toBe(
      true,
    );
  }
});

it("does not choose a pair from three members", () => {
  const request = vi.fn();
  vi.stubGlobal("fetch", request);
  render(
    <ReportPage
      data={{
        ...data,
        members: [...data.members, { ...data.members[0], id: "third" }],
      }}
      dashboard
    />,
  );
  screen.getByText(en.twoOnly);
  expect(request).not.toHaveBeenCalled();
});

it("inspects saved matches safely without editing or writing", async () => {
  const rule = {
    id: "test",
    name: "Shop",
    pattern: "shop",
    mode: "contains",
    field: "both",
    category_id: "g",
    allocation: "payer",
    account_id: null,
    member_id: null,
    minimum: null,
    maximum: "2000",
    active: true,
    count: 1,
    duplicate_of: null,
  };
  const row = {
    ...booking,
    description: "<img src=x> SHOP",
    description_hit: "SHOP",
    counterparty_hit: "",
    evaluation: "below",
    duplicate_of: null,
  };
  const request = vi.fn(async (url: string) =>
    Response.json(
      url.endsWith("/categories")
        ? categories
        : url.endsWith("/rules")
          ? [rule]
          : [row],
    ),
  );
  vi.stubGlobal("fetch", request);
  const { container } = render(<RulesPage data={data} />);
  fireEvent.click(
    await screen.findByRole("button", { name: /Matching transactions/ }),
  );
  await waitFor(() =>
    expect(container.querySelector("mark")?.textContent).toBe("SHOP"),
  );
  expect(container.querySelector("img")).toBeNull();
  expect(screen.queryByLabelText(en.pattern)).toBeNull();
  expect(request.mock.calls.at(-1)?.[0]).toMatch(/preview\?key=test$/);
});

function setupSettlement(initial = report) {
  let updated = false;
  const request = vi.fn(async (url: string, options: RequestInit) => {
    if (url.endsWith("recommendation"))
      return Response.json({ ...period, last: null });
    if (url.endsWith("settlements")) return Response.json([]);
    if (url.endsWith("categories")) return Response.json(categories);
    if (url.endsWith("decisions") || url.endsWith("/rules")) {
      updated = true;
      return Response.json({ id: "one" });
    }
    if (url.includes("rules?")) return Response.json([]);
    if (url.endsWith("preview")) return Response.json([]);
    if (url.includes("/report?"))
      return Response.json(
        updated
          ? {
              ...report,
              lines: [],
              pending: 0,
              unresolved: "0",
              debtor: null,
              creditor: null,
              reimbursement: "0",
            }
          : initial,
      );
    throw new Error(options.method);
  });
  vi.stubGlobal("fetch", request);
  render(<ReportPage data={data} dashboard={false} />);
  return request;
}
it("applies a single decision and refreshes the queue and payment direction", async () => {
  const request = setupSettlement();
  await screen.findByText(/Robin owes Alex/);
  const button = await screen.findByRole("button", { name: en.shared });
  await waitFor(() =>
    expect(screen.getAllByText(en.empty).length).toBeGreaterThanOrEqual(8),
  );
  fireEvent.click(button);
  await screen.findByText(en.cleared);
  screen.getByText(en.balanced);
  const calls = request.mock.calls.filter(([url]) => url.endsWith("decisions"));
  expect(calls).toHaveLength(1);
  expect(JSON.parse(String(calls[0][1].body))).toEqual({
    ids: ["one"],
    category_id: "g",
    allocation: "shared",
  });
});
it("opens a reusable decision and debounces edited keyword and range", async () => {
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  const request = setupSettlement();
  fireEvent.click(await screen.findByLabelText(en.remember));
  fireEvent.click(screen.getByRole("button", { name: en.shared }));
  change(screen.getByLabelText(en.pattern), "Market");
  change(screen.getByLabelText(en.fromAmount), "20,01");
  change(screen.getByLabelText(en.toAmount), "20");
  screen.getByText(en.badRange);
  change(screen.getByLabelText(en.toAmount), "30");
  await screen.findByText(/Matching transactions/);
  const posts = request.mock.calls.filter(
    ([, options]) => options.method === "POST",
  );
  expect(posts).toHaveLength(1);
  expect(JSON.parse(String(posts[0][1].body))).toMatchObject({
    name: "Market",
    pattern: "Market",
    minimum: "2001",
    maximum: "3000",
    allocation: "shared",
  });
  expect(screen.queryByRole("checkbox", { name: en.applyExisting })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: en.saveRule }));
  await screen.findByText(en.cleared);
  screen.getByText(en.balanced);
  const call = request.mock.calls.find(([url]) => url.endsWith("/rules"));
  expect(JSON.parse(String(call?.[1].body))).toEqual({
    source: booking.id,
    rule: expect.objectContaining({ pattern: "Market", allocation: "shared" }),
  });
  vi.restoreAllMocks();
});
it("keeps actual spending and assigned costs separate across chart modes", () => {
  const paidForOther = {
    ...booking,
    status: "personal",
    allocation: "second",
    shares: { owner: "0", second: "1001" },
  };
  const lines = [paidForOther, small];
  expect(spending(lines, "owner", false).sum).toBe("1001");
  expect(spending(lines, "owner", true).sum).toBe("2000");
  expect(spending(lines, "second", true).points).toEqual([]);
  expect(memberExpenses({ ...report, lines }, "second").own).toBe("1001");
  expect(memberExpenses({ ...report, lines }, "owner").otherPaid).toEqual([
    paidForOther,
  ]);
});

const rentRule = {
  id: "rent",
  duplicate_of: null,
  count: 3,
  pattern: "Wiener Wohnen",
  name: "Rent",
  category_id: "g",
  allocation: "shared",
  active: false,
  field: "both",
  mode: "contains",
  account_id: null,
  member_id: null,
  minimum: null,
  maximum: null,
};
it("offers the existing inactive rule after a duplicate response and reuses its ID", async () => {
  const saved = vi.fn();
  const request = vi.fn(async (url: string, options: RequestInit) => {
    if (url.endsWith("preview")) return Response.json([]);
    if (options.method !== "POST") return Response.json([rentRule]);
    const body = JSON.parse(String(options.body));
    return body.id
      ? Response.json({ id: body.id })
      : Response.json({ detail: "duplicateRule", id: "rent" }, { status: 409 });
  });
  vi.stubGlobal("fetch", request);
  render(
    <RuleEditor
      data={data}
      categories={categories}
      source={{
        ...booking,
        allocation: "shared",
        counterparty: "Wiener Wohnen",
      }}
      close={vi.fn()}
      onSaved={saved}
    />,
  );
  await screen.findByText(en.relatedRules);
  fireEvent.click(screen.getByText(en.saveRule));
  await screen.findByText(en.duplicateRule);
  expect(saved).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText(en.editInactive));
  fireEvent.click(screen.getByLabelText(en.active));
  fireEvent.click(screen.getByText(en.saveRule));
  await waitFor(() => expect(saved).toHaveBeenCalledOnce());
  const calls = request.mock.calls.filter(
    ([url, options]) => url.endsWith("/rules") && options.method === "POST",
  );
  expect(JSON.parse(String(calls[1][1].body))).toMatchObject({
    id: "rent",
    rule: { active: true },
  });
});
it.each(["en", "de-AT"] as const)(
  "distinguishes same-name conflicts by ID and outcome in %s",
  async (lang) => {
    selectLanguage(lang);
    const strings = lang === "en" ? en : de;
    const conflicts = [
      { ...rentRule, active: true },
      { ...rentRule, active: true, id: "personal", allocation: "second" },
    ];
    const item = {
      ...booking,
      allocation_source: "conflict:Rent, Rent",
      conflicts,
    };
    vi.stubGlobal("fetch", async (url: string) =>
      Response.json(
        url.endsWith("categories")
          ? categories
          : url.endsWith("settlements")
            ? []
            : url.endsWith("recommendation")
              ? { ...period, last: null }
              : { ...report, lines: [item] },
      ),
    );
    const { container } = render(<ReportPage data={data} dashboard={false} />);
    const actions = await screen.findAllByRole("button", {
      name: strings.editRule,
    });
    expect(actions).toHaveLength(2);
    expect(container.querySelectorAll(".difference")).toHaveLength(2);
    expect(screen.queryByText(/Rent, Rent/)).toBeNull();
    fireEvent.click(actions[1]);
    expect(
      screen.getByLabelText<HTMLSelectElement>(strings.allocation).value,
    ).toBe("second");
  },
);

const credit = {
  ...booking,
  id: "credit",
  amount: "500",
  status: "refundReview",
};
it("links a possible refund to review with the settlement dates", async () => {
  setupSettlement({ ...report, lines: [credit] });
  const link = await screen.findByRole("link", { name: en.refundReview });
  expect(link.getAttribute("href")).toBe(
    "/households/one/review?id=credit&start=2026-09-01&end=2026-09-30&from=settlement",
  );
});

function openReview(rows: Expense[], query: string) {
  window.history.replaceState(null, "", query);
  const request = vi.fn(async (url: string, options: RequestInit) => {
    if (options.method === "POST")
      return Response.json({ detail: "refundLimit" }, { status: 422 });
    if (url.endsWith("/categories")) return Response.json(categories);
    if (url.endsWith("/minimum")) return Response.json({ minimum: "1000" });
    if (url.includes("/refund-candidates?"))
      return Response.json([{ ...booking, refundable_before: "400" }]);
    return Response.json(rows);
  });
  vi.stubGlobal("fetch", request);
  render(<ReviewPage data={data} />);
  return request;
}

it("shows a direct non-pending booking and resets only selected fields", async () => {
  const request = openReview(
    [{ ...small, allocation_source: "manual" }, booking],
    "?id=two",
  );
  await screen.findByText("Small");
  expect(screen.queryByText(booking.description)).toBeNull();
  screen.getByRole("link", { name: en.reviewQueue });
  fireEvent.click(screen.getByLabelText(/Select all/));
  change(screen.getByLabelText(en.resetField), "category");
  fireEvent.click(screen.getByRole("button", { name: en.automaticRules }));
  await screen.findByText(en.refundLimit);
  const [url, options] = request.mock.calls.at(-1)!;
  expect(url).toBe("/api/households/one/decisions/reset");
  expect(JSON.parse(String(options.body))).toEqual({
    field: "category",
    ids: ["two"],
  });
});

it.each(["link", "exclude"])(
  "submits a credit decision to %s from review",
  async (action) => {
    const request = openReview(
      [credit],
      "?id=credit&start=2026-09-01&end=2026-09-30&from=settlement",
    );
    fireEvent.click(await screen.findByLabelText(/Select all/));
    await screen.findByRole("option", { name: /Available/ });
    expect(
      screen.getByRole("link", { name: en.settlement }).getAttribute("href"),
    ).toContain("settlement?start=2026-09-01&end=2026-09-30");
    if (action === "link") change(screen.getByLabelText(en.refundHint), "one");
    else change(screen.getByLabelText(en.allocation), "excluded");
    fireEvent.click(screen.getByRole("button", { name: /Apply once/ }));
    await screen.findByText(en.refundLimit);
    expect(JSON.parse(String(request.mock.calls.at(-1)![1].body))).toEqual({
      ids: ["credit"],
      ...(action === "link"
        ? { refund_of: "one" }
        : { allocation: "excluded" }),
    });
  },
);

it("explains the saved period before linking a missed credit", async () => {
  const missed = { ...credit, status: "incoming", correction: period };
  openReview([missed], "?id=credit");
  fireEvent.click(await screen.findByLabelText(/Select all/));
  await screen.findByText(/Linking this credit changes the calculation/);
  await screen.findByRole("option", { name: /Available/ });
});

it("blocks a provisional correction even after a legacy provisional revision", async () => {
  const original = {
    ...snapshot,
    id: "original",
    status: "superseded",
    report: { ...report, provisional: false },
  };
  vi.stubGlobal("fetch", async (url: string) =>
    Response.json(
      url.endsWith("settlements")
        ? [{ ...snapshot, previous: original.id }, original]
        : report,
    ),
  );
  window.history.replaceState(null, "", "?month=2026-09");
  render(<ReportPage data={data} dashboard={false} />);
  await screen.findByText(en.provisionalRevision);
  expect(
    screen.getByRole<HTMLButtonElement>("button", { name: en.saveRevision })
      .disabled,
  ).toBe(true);
  expect(screen.queryByLabelText(en.acceptProvisional)).toBeNull();
});
