import {
  list,
  object,
  string,
  nullable,
  integer,
  optional,
} from "./validation";
import { provider, type Account } from "./accounts";
import { send, serverError } from "./client";
const decodeBatches = list(
  object((row) => ({
    id: string(row.id),
    account_id: string(row.account_id),
    bank_provider: provider(row.bank_provider),
    imported_at: string(row.imported_at),
    coverage_start: nullable(row.coverage_start),
    coverage_end: nullable(row.coverage_end),
    first: nullable(row.first),
    last: nullable(row.last),
    count: integer(row.count),
  })),
);
const recordNumber = optional(integer);
const issues = list(
  object((row) => ({
    code: string(row.code),
    record: recordNumber(row.record),
    field: nullable(row.field),
  })),
);
const result = object((row) => ({
  outcome: string(row.outcome),
  total_count: integer(row.total_count),
  imported_count: integer(row.imported_count),
  duplicate_count: integer(row.duplicate_count),
  ambiguous_count: integer(row.ambiguous_count),
  missing_count: integer(row.missing_count),
  invalid_count: integer(row.invalid_count),
  first_booking_date: nullable(row.first_booking_date),
  last_booking_date: nullable(row.last_booking_date),
  batch_id: nullable(row.batch_id),
  verification: string(row.verification),
  warnings: issues(row.warnings),
  errors: issues(row.errors),
}));
export type ImportResult = ReturnType<typeof result>;

export const batches = (base: string) => ({
  path: base + "/imports",
  decode: decodeBatches,
});
export type Coverage = { start: string; end: string };
export async function upload(
  base: string,
  target: Account,
  file: File,
  coverage?: Coverage,
) {
  const params = new URLSearchParams({ provider: target.bank_provider });
  if (coverage) {
    params.set("coverage_start", coverage.start);
    params.set("coverage_end", coverage.end);
  }
  const { ok, data } = await send(
    base + "/accounts/" + target.id + "/imports?" + params,
    file,
    "application/octet-stream",
  );
  // Rejected imports can carry a complete result on HTTP 422 or 500.
  if (!ok && !(data && typeof data === "object" && "outcome" in data))
    throw serverError(data);
  return result(data);
}
