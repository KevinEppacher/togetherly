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

it("prefills an exact rule, permits editing and previews without saving", async () => {
  const request = vi.fn().mockResolvedValue(Response.json([booking]));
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
  await waitFor(() => expect(request).toHaveBeenCalledOnce());
  await screen.findByText(/Matching transactions/);
  expect(request.mock.calls[0][0]).toBe("/api/households/one/rules/preview");
  expect(JSON.parse(request.mock.calls[0][1].body)).toMatchObject({
    pattern: "Adjusted",
    mode: "exact",
    allocation: "unresolved",
    field: "counterparty",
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
