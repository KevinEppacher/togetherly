import type { Match, Rule, RuleInput } from "../api/expenses";
import { minorUnits, money } from "../i18n/financial";
export function inputOf(rule: Rule): RuleInput {
  const {
    name,
    pattern,
    field,
    mode,
    minimum,
    maximum,
    category_id,
    allocation,
    active,
    account_id,
    member_id,
  } = rule;
  return {
    name,
    pattern,
    field,
    mode,
    minimum,
    maximum,
    category_id,
    allocation,
    active,
    account_id,
    member_id,
  };
}
export function range(locale: string, rule: RuleInput) {
  const format = (x: string) => money(locale, x, "EUR");
  return [
    format(rule.minimum ?? "0"),
    rule.maximum ? format(rule.maximum) : "∞",
  ].join(" – ");
}
export function readRule(form: FormData) {
  const text = (key: string) => String(form.get(key) ?? "").trim();
  const scope = text("scope");
  const minimum = minorUnits(text("minimum")),
    maximum = minorUnits(text("maximum"));
  if (
    (text("minimum") && !minimum) ||
    (text("maximum") && !maximum) ||
    (minimum && maximum && BigInt(minimum) > BigInt(maximum))
  )
    return null;
  return {
    name: text("name") || text("pattern").slice(0, 150),
    pattern: text("pattern"),
    field: text("field"),
    mode: text("mode"),
    minimum,
    maximum,
    category_id: text("category_id") || null,
    allocation: text("allocation"),
    active: form.has("active"),
    account_id: scope.startsWith("a:") ? scope.slice(2) : null,
    member_id: scope.startsWith("m:") ? scope.slice(2) : null,
  };
}
export function impact(rows: Match[], id?: string) {
  const effective = rows.filter(
    (x) =>
      ["alreadyApplied", "wouldApply"].includes(x.evaluation) &&
      BigInt(x.amount) < 0n,
  );
  const paid = effective.reduce(
    (v, x) => (!id || x.payer === id ? v - BigInt(x.amount) : v),
    0n,
  );
  const share = effective.reduce(
    (v, x) => v + BigInt(x.shares[id ?? ""] ?? 0),
    0n,
  );
  return { count: effective.length, paid: String(paid), share: String(share) };
}

export function decimal(locale: string, value?: string | null) {
  if (!value) return "";
  const cents = BigInt(value);
  const separator =
    new Intl.NumberFormat(locale, { minimumFractionDigits: 1 })
      .formatToParts(0)
      .find((x) => x.type === "decimal")?.value ?? ".";
  return (
    String(cents / 100n) + separator + String(cents % 100n).padStart(2, "0")
  );
}
