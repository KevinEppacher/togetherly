import {
  boolean,
  list,
  object,
  string,
  nullable,
  integer,
  invalid,
} from "./validation";
export function amount(value: unknown) {
  return typeof value === "string" && /^-?\d+$/.test(value) ? value : invalid();
}
const decodeCategories = list(
  object((row) => ({
    id: string(row.id),
    name: string(row.name),
    system_key: nullable(row.system_key),
    is_active: boolean(row.is_active),
  })),
);

function summary(row: Record<string, unknown>) {
  return {
    id: string(row.id),
    booking_date: string(row.booking_date),
    account_id: string(row.account_id),
    description: string(row.description),
    counterparty_name: nullable(row.counterparty_name),
    category_id: nullable(row.category_id),
    amount_minor: amount(row.amount_minor),
    currency: string(row.currency),
  };
}
const decodeItems = list(object(summary));
const decodePage = object((row) => ({
  total: integer(row.total),
  items: decodeItems(row.items),
}));
const detail = object((row) => ({
  ...summary(row),
  import_batch_id: string(row.import_batch_id),
  secondary_date: nullable(row.secondary_date),
  source_timestamp: nullable(row.source_timestamp),
  counterparty_iban: nullable(row.counterparty_iban),
}));

export type Category = ReturnType<typeof decodeCategories>[number];
export type Transaction = ReturnType<typeof summary>;
export type SortColumn = "booking_date" | "counterparty" | "amount";
export type SortOrder = "asc" | "desc";
export type TransactionQuery = {
  filters: string;
  sort: SortColumn;
  order: SortOrder;
  page: number;
  size: number;
};

export function transactions(base: string, query: TransactionQuery) {
  const params = new URLSearchParams(query.filters);
  params.set("sort", query.sort);
  params.set("order", query.order);
  params.set("page", String(query.page));
  params.set("size", String(query.size));
  return { path: base + "/transactions?" + params, decode: decodePage };
}
export const categories = (base: string) => ({
  path: base + "/categories",
  decode: decodeCategories,
});
export const transactionDetails = (base: string, id: string) => ({
  path: base + "/transactions/" + id,
  decode: detail,
});
