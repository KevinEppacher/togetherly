import { getJson } from "./client";

export type Decode<T> = (value: unknown) => T;
function invalid(): never {
  throw Error("unexpected_response");
}
function string(value: unknown) {
  return typeof value === "string" ? value : invalid();
}
function integer(value: unknown) {
  return typeof value === "number" && Number.isSafeInteger(value)
    ? value
    : invalid();
}
function boolean(value: unknown) {
  return typeof value === "boolean" ? value : invalid();
}
function optional<T>(decode: Decode<T>) {
  return (value: unknown) => (value === null ? null : decode(value));
}
export function list<T>(decode: Decode<T>) {
  return (value: unknown) =>
    Array.isArray(value) ? value.map(decode) : invalid();
}
function object<S extends Record<string, Decode<unknown>>>(shape: S) {
  return (value: unknown) => {
    if (!value || typeof value !== "object") invalid();
    const fields = Object.entries(shape).map(([key, decode]) => [
      key,
      decode(Reflect.get(value, key)),
    ]);
    return Object.fromEntries(fields) as { [K in keyof S]: ReturnType<S[K]> };
  };
}
function provider(value: unknown) {
  if (value === "george" || value === "raiffeisen") return value;
  return invalid();
}
function amount(value: unknown) {
  return typeof value === "string" && /^-?\d+$/.test(value) ? value : invalid();
}
const nullable = optional(string);
export const household = object({ id: string, name: string });
export const member = object({
  id: string,
  display_name: string,
  preferred_locale: string,
});
export const account = object({
  id: string,
  display_name: string,
  owner_id: string,
  bank_provider: provider,
  is_active: boolean,
  iban: nullable,
});
export const households = list(household),
  members = list(member),
  accounts = list(account);
export const categories = list(
  object({ id: string, name: string, system_key: nullable }),
);
const summary = {
  id: string,
  booking_date: string,
  account_id: string,
  description: string,
  counterparty_name: nullable,
  category_id: nullable,
  amount_minor: amount,
  currency: string,
};
export const page = object({ total: integer, items: list(object(summary)) });
export const detail = object({
  ...summary,
  import_batch_id: string,
  secondary_date: nullable,
  source_timestamp: nullable,
  counterparty_iban: nullable,
});
export const batches = list(
  object({
    id: string,
    account_id: string,
    bank_provider: provider,
    imported_at: string,
    coverage_start: nullable,
    coverage_end: nullable,
    first: nullable,
    last: nullable,
    count: integer,
  }),
);
const issues = list(
  object({ code: string, record: optional(integer), field: nullable }),
);
const result = object({
  outcome: string,
  total_count: integer,
  imported_count: integer,
  duplicate_count: integer,
  ambiguous_count: integer,
  missing_count: integer,
  invalid_count: integer,
  first_booking_date: nullable,
  last_booking_date: nullable,
  batch_id: nullable,
  verification: string,
  warnings: issues,
  errors: issues,
});
export type ImportResult = ReturnType<typeof result>;
export type Account = ReturnType<typeof account>;
export type Workspace = {
  householdId: string;
  base: string;
  accounts: Account[];
  members: ReturnType<typeof members>;
};
export type MemberInput = Omit<ReturnType<typeof member>, "id">;
export type AccountInput = Omit<Account, "id">;
export class ApiError extends Error {}
export async function read<T>(
  path: string,
  decode: Decode<T>,
  signal: AbortSignal,
) {
  return decode(await getJson(path, signal));
}
async function send<T>(
  path: string,
  body: BodyInit,
  contentType: string,
  decode: Decode<T>,
  method = "POST",
) {
  const response = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": contentType },
    body,
    cache: "no-store",
  });
  const data: unknown = await response.json();
  if (
    !response.ok &&
    !(data && typeof data === "object" && "outcome" in data)
  ) {
    throw new ApiError(
      data && typeof data === "object" && "detail" in data
        ? string(data.detail)
        : "failure",
    );
  }
  return decode(data);
}
export const setup = (name: string, members: MemberInput[]) =>
  send(
    "households",
    JSON.stringify({ name, members }),
    "application/json",
    household,
  );
export const addMember = (base: string, input: MemberInput) =>
  send(base + "/members", JSON.stringify(input), "application/json", member);
export const saveAccount = (base: string, input: AccountInput, id?: string) =>
  send(
    base + "/accounts" + (id ? "/" + id : ""),
    JSON.stringify(input),
    "application/json",
    account,
    id ? "PATCH" : "POST",
  );
export function upload(
  base: string,
  target: Account,
  file: File,
  coverage?: { start: string; end: string },
) {
  const params = new URLSearchParams({ provider: target.bank_provider });
  if (coverage) {
    params.set("coverage_start", coverage.start);
    params.set("coverage_end", coverage.end);
  }
  return send(
    base + "/accounts/" + target.id + "/imports?" + params,
    file,
    "application/octet-stream",
    result,
  );
}
