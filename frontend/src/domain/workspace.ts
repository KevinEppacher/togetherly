import type { Expense, Report } from "../api/expenses";
export const magnitude = (x: Expense) => BigInt(x.amount.replace(/^-/, ""));
export function descending(rows: Expense[]) {
  return [...rows].sort((a, b) =>
    magnitude(a) > magnitude(b) ? -1 : magnitude(a) < magnitude(b) ? 1 : 0,
  );
}
export const total = (rows: Expense[]) =>
  String(rows.reduce((v, x) => v - BigInt(x.amount), 0n));
export const volume = (rows: Expense[]) =>
  String(rows.reduce((v, x) => v + magnitude(x), 0n));
export function memberExpenses(report: Report, id: string) {
  const included = descending(report.lines.filter((x) => id in x.shares));
  const joint = included.filter((x) => x.allocation === "shared");
  const personal = included.filter(
    (x) => x.allocation !== "shared" && BigInt(x.shares[id]) !== 0n,
  );
  const otherPaid = included.filter(
    (x) => x.payer === id && x.allocation !== "shared" && x.shares[id] === "0",
  );
  return {
    joint,
    personal,
    otherPaid,
    sharedPaid: total(joint.filter((x) => x.payer === id)),
    own: total(personal),
  };
}
export function spending(rows: Expense[], id: string, all: boolean) {
  const groups = new Map<string, { item: Expense; value: bigint }>();
  let sum = 0n;
  for (const x of rows) {
    if (
      x.payer !== id ||
      x.status === "movement" ||
      BigInt(x.amount) >= 0n ||
      (!all && !(id in x.shares))
    )
      continue;
    const value = (groups.get(x.category)?.value ?? 0n) - BigInt(x.amount);
    groups.set(x.category, { item: x, value });
    sum -= BigInt(x.amount);
  }
  return {
    sum: String(sum),
    points: [...groups.values()]
      .sort((a, b) => (a.value > b.value ? -1 : a.value < b.value ? 1 : 0))
      .map(({ item, value }) => ({
        item,
        amount: String(value),
        size: Number(value),
        fraction: Number((value * 1000n + sum / 2n) / sum) / 1000,
      })),
  };
}
export function categoryColor(key: string) {
  let hash = 0;
  for (const ch of key) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  return "hsl(" + (hash % 360) + " 46% 39%)";
}
