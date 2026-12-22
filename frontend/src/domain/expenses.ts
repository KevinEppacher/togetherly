import type { TFunction } from "i18next";
import type { Category } from "../api/transactions";
import type { Expense, Period } from "../api/expenses";
import { minorUnits } from "../i18n/financial";

export function categoryName(t: TFunction, name: string, key: string | null) {
  return key && key === name
    ? t("catalog." + key, { defaultValue: name })
    : name;
}
export function label(t: TFunction, item: Category) {
  return categoryName(t, item.name, item.system_key);
}
export function allocationName(
  t: TFunction,
  value: string,
  names: Record<string, string>,
) {
  return names[value] ? t("entire", { name: names[value] }) : t(value);
}
export function provenance(t: TFunction, source: string) {
  if (source.startsWith("conflict:")) return t("conflicting");
  const divider = source.indexOf(":");
  return divider < 0
    ? t(source)
    : t(source.slice(0, divider), { name: source.slice(divider + 1) });
}
export function periodFromUrl(): Period {
  const query = new URLSearchParams(window.location.search);
  const today = new Date();
  const month =
    query.get("month") ||
    today.getFullYear() + "-" + String(today.getMonth() + 1).padStart(2, "0");
  const [year, index] = month.split("-").map(Number);
  return {
    start: query.get("start") || month + "-01",
    end: query.get("end") || month + "-" + new Date(year, index, 0).getDate(),
  };
}
export function filterReview<T extends Expense>(
  rows: T[],
  query: URLSearchParams,
) {
  const status = reviewStatus(query);
  const min = minorUnits(query.get("min_minor") || "0");
  const max = minorUnits(query.get("max_minor") || "92233720368547758.08");
  const start = query.get("start") || "",
    end = query.get("end") || "9999-12-31";
  if (min === null || max === null || BigInt(min) > BigInt(max) || start > end)
    return null;
  return rows.filter((x) => {
    const gross = query.has("gross");
    if (gross && (BigInt(x.amount) >= 0n || x.status === "movement"))
      return false;
    if (
      status === "pending"
        ? !["unresolved", "refundReview"].includes(x.status)
        : status !== "all" &&
          status !== x.status &&
          !(gross && status === "excluded" && x.status === "below")
    )
      return false;
    const magnitude = BigInt(x.amount.replace(/^-/, ""));
    return (
      x.day >= start &&
      x.day <= end &&
      magnitude >= BigInt(min) &&
      magnitude <= BigInt(max) &&
      (["account", "payer", "category", "id"] as const).every(
        (k) => !query.get(k) || query.get(k) === x[k],
      )
    );
  });
}
export function reviewStatus(query: URLSearchParams) {
  return query.get("status") || (query.get("id") ? "all" : "pending");
}
