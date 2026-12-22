import { sendJson, send, serverError, ApiError } from "./client";
import {
  boolean,
  integer,
  list,
  nullable,
  object,
  string,
  invalid,
} from "./validation";
import { amount } from "./transactions";

const amounts = object((row) =>
  Object.fromEntries(
    Object.entries(row).map(([id, value]) => [id, amount(value)]),
  ),
);
function ruleFields(r: Record<string, unknown>) {
  return {
    name: string(r.name),
    pattern: string(r.pattern),
    mode: string(r.mode),
    field: string(r.field),
    category_id: nullable(r.category_id),
    allocation: string(r.allocation),
    active: boolean(r.active),
    member_id: nullable(r.member_id),
    account_id: nullable(r.account_id),
    minimum: nullable(r.minimum),
    maximum: nullable(r.maximum),
  };
}
const conflicts = list(
  object((r) => ({ ...ruleFields(r), id: nullable(r.id) })),
);
const line = object((r) => ({
  id: string(r.id),
  day: string(r.day),
  account: string(r.account),
  bank: string(r.bank),
  payer: string(r.payer),
  description: string(r.description),
  counterparty: string(r.counterparty),
  amount: amount(r.amount),
  category: string(r.category),
  name: string(r.name),
  system: nullable(r.system),
  category_source: string(r.category_source),
  allocation: string(r.allocation),
  allocation_source: string(r.allocation_source),
  refund_of: nullable(r.refund_of),
  original_day: nullable(r.original_day),
  original_amount: nullable(r.original_amount),
  original_payer: nullable(r.original_payer),
  original_source: nullable(r.original_source),
  refundable_before: nullable(r.refundable_before),
  status: string(r.status),
  shares: amounts(r.shares),
  conflicts: conflicts(r.conflicts),
}));
const lines = list(line);
const matches = list(
  object((r) => ({
    ...line(r),
    evaluation: string(r.evaluation),
    duplicate_of: nullable(r.duplicate_of),
    description_hit: string(r.description_hit),
    counterparty_hit: string(r.counterparty_hit),
  })),
);
export type Match = ReturnType<typeof matches>[number];
const rankings = list(
  object((r) => ({
    category: string(r.category),
    name: string(r.name),
    system: nullable(r.system),
    total: amount(r.total),
    paid: amounts(r.paid),
    basis_points: integer(r.basis_points),
  })),
);
const people = list(
  object((r) => ({
    id: string(r.id),
    name: string(r.name),
    paid: amount(r.paid),
    share: amount(r.share),
    balance: amount(r.balance),
  })),
);
const coverage = list(
  object((r) => ({
    account: string(r.account),
    name: string(r.name),
    complete: boolean(r.complete),
    ranges: list(string)(r.ranges),
  })),
);
const report = object((r) => ({
  version: string(r.version),
  start: string(r.start),
  end: string(r.end),
  minimum: amount(r.minimum),
  members: people(r.members),
  lines: lines(r.lines),
  ranking: rankings(r.ranking),
  coverage: coverage(r.coverage),
  gross: amount(r.gross),
  included: amount(r.included),
  joint: amount(r.joint),
  personal: amount(r.personal),
  below: amount(r.below),
  excluded: amount(r.excluded),
  unresolved: amount(r.unresolved),
  pending: integer(r.pending),
  provisional: boolean(r.provisional),
  debtor: nullable(r.debtor),
  creditor: nullable(r.creditor),
  reimbursement: amount(r.reimbursement),
}));
const snapshots = list(
  object((r) => ({
    id: string(r.id),
    previous: nullable(r.previous),
    created: string(r.created),
    settled_at: nullable(r.settled_at),
    status: string(r.status),
    report: report(r.report),
  })),
);
const rules = list(
  object((r) => ({
    ...ruleFields(r),
    id: string(r.id),
    duplicate_of: nullable(r.duplicate_of),
    count: integer(r.count),
  })),
);
const minimum = object((r) => amount(r.minimum));
const changed = object((r) => string(r.id) || invalid());
export type Expense = ReturnType<typeof lines>[number];
export type Report = ReturnType<typeof report>;
export type Snapshot = ReturnType<typeof snapshots>[number];
export type Ranking = ReturnType<typeof rankings>[number];
export type Rule = ReturnType<typeof rules>[number];
export type RuleInput = ReturnType<typeof ruleFields>;
export type EditableRule = RuleInput & { id: string };
export type Period = { start: string; end: string };
export type Decision = {
  ids: string[];
  category_id?: string;
  allocation?: string;
  refund_of?: string;
};
export const getMinimum = (base: string) => ({
  path: base + "/minimum",
  decode: minimum,
});
export const getRules = (base: string, source?: string) => ({
  path:
    base + "/rules" + (source ? "?source=" + encodeURIComponent(source) : ""),
  decode: rules,
});
const correctionPeriod = object((r) => ({
  start: string(r.start),
  end: string(r.end),
}));
const reviewLines = list(
  object((r) => ({
    ...line(r),
    correction: r.correction == null ? null : correctionPeriod(r.correction),
  })),
);
export const getReview = (base: string) => ({
  path: base + "/review",
  decode: reviewLines,
});
export const getHistory = (base: string) => ({
  path: base + "/settlements",
  decode: snapshots,
});
export const getReport = (base: string, period: Period) => ({
  path: base + "/report?" + new URLSearchParams(period),
  decode: report,
});
export const getRanking = (
  base: string,
  filters: Period & { account: string; owner: string; group: string },
) => ({
  path: base + "/ranking?" + new URLSearchParams(filters),
  decode: rankings,
});
export const setMinimum = (base: string, minimum: string) =>
  sendJson(base + "/minimum", { minimum }, changed);
export const saveCategory = (
  base: string,
  name: string,
  id?: string,
  active = true,
) => sendJson(base + "/categories", { name, id, active }, changed);
export const decide = (base: string, input: Decision) =>
  sendJson(base + "/decisions", input, changed);
export const preview = (base: string, rule: RuleInput, id?: string) =>
  sendJson(base + "/rules/preview" + (id ? "?key=" + id : ""), rule, matches);
export class DuplicateRule extends ApiError {
  constructor(readonly id: string) {
    super("duplicateRule");
  }
}
export async function saveRule(
  base: string,
  rule: RuleInput,
  id?: string,
  source?: string,
) {
  const { ok, data } = await send(
    base + "/rules",
    JSON.stringify({ rule, id, source }),
    "application/json",
  );
  if (!ok) {
    const error = serverError(data);
    if (error.message === "duplicateRule")
      throw new DuplicateRule(changed(data));
    throw error;
  }
  return changed(data);
}
export const removeRule = (base: string, id: string) =>
  sendJson(base + "/rules/" + id + "/remove", {}, changed);
export const reapply = (base: string, unresolved: boolean) =>
  sendJson(base + "/rules/apply?unresolved=" + unresolved, {}, changed);
export const saveReport = (
  base: string,
  period: Period,
  previous: string | undefined,
  accept_overlap: boolean,
  accept_provisional: boolean,
  version: string,
) =>
  sendJson(
    base + "/settlements",
    { ...period, version, previous, accept_overlap, accept_provisional },
    changed,
  );
export const completeReport = (base: string, id: string) =>
  sendJson(base + "/settlements/" + id + "/complete", {}, changed);

const recommendation = object((r) => ({
  start: string(r.start),
  end: string(r.end),
  last: nullable(r.last),
}));
export const getRecommendation = (base: string) => ({
  path: base + "/recommendation",
  decode: recommendation,
});

export const getRefundCandidates = (
  base: string,
  day: string,
  credit: string,
) => ({
  path: base + "/refund-candidates?" + new URLSearchParams({ day, credit }),
  decode: lines,
});

export type ResetField = "both" | "category" | "allocation";
export const resetDecisions = (
  base: string,
  ids: string[],
  field: ResetField,
) => sendJson(base + "/decisions/reset", { ids, field }, changed);
