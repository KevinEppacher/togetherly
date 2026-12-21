import { it, expect, vi, afterEach } from "vitest";
import { transactions } from "./transactions";
import { read, ApiError } from "./client";
import { saveAccount } from "./accounts";
import { transaction, workspace } from "../../tests/workspace";

const { path, decode } = transactions(workspace.base, {
  filters: "",
  page: 1,
  size: 25,
  order: "desc",
  sort: "booking_date",
});
afterEach(() => vi.unstubAllGlobals());

it.each(["-9223372036854775808", "9223372036854775807", "-1"])(
  "preserves %s minor units as text",
  async (amount_minor) => {
    vi.stubGlobal("fetch", async () =>
      Response.json({ total: 1, items: [{ ...transaction, amount_minor }] }),
    );
    const result = await read(path, decode, new AbortController().signal);
    expect(result.items[0].amount_minor).toBe(amount_minor);
  },
);

it.each([
  null,
  {},
  { total: 1, items: [null] },
  { total: 1, items: [{ ...transaction, amount_minor: 1 }] },
  { total: 1, items: [{ ...transaction, amount_minor: "1.50" }] },
])("rejects invalid transaction responses %j", (value) => {
  expect(() => decode(value)).toThrow("unexpected_response");
});

it("retains a structured server error on a failed write", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json({ detail: "duplicate_iban" }, { status: 409 }),
  );
  const failure = saveAccount(workspace.base, workspace.accounts[0]);
  await expect(failure).rejects.toBeInstanceOf(ApiError);
  await expect(failure).rejects.toThrow("duplicate_iban");
});
