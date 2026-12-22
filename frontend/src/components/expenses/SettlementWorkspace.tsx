import { Conflicts } from "./RuleSummary";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import type { Workspace } from "../../workspace";
import {
  decide,
  type Expense,
  type Report,
  type EditableRule,
} from "../../api/expenses";
import { categories, type Category } from "../../api/transactions";
import { householdRoute } from "../../api/routes";
import { day, money } from "../../i18n/financial";
import { provenance } from "../../domain/expenses";
import { descending, volume } from "../../domain/workspace";
import { useResource, useSubmission } from "../../hooks/useResource";
import { Feedback } from "../Feedback";
import { RuleEditor } from "./RuleEditor";
import { CategorySelect } from "./Controls";
import { ExpenseList, PartnerPanel } from "./PartnerPanel";

type Props = { data: Workspace; report: Report; refresh: () => void };
function ReviewCard({
  item,
  data,
  report,
  options,
  refresh,
  skip,
  learn,
  edit,
}: {
  item: Expense;
  options: Category[];
  skip: () => void;
  learn: (x: Expense) => void;
  edit: (rule: EditableRule) => void;
} & Props) {
  const {
    t,
    i18n: { language },
  } = useTranslation();
  const { pending, error, run } = useSubmission();
  const [left, right] = report.members;
  const credit = item.status === "refundReview";
  const fallback = options.find((c) => c.system_key === "other" && c.is_active);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const allocation = (
      event.nativeEvent as SubmitEvent
    ).submitter?.getAttribute("value");
    if (!allocation || pending) return;
    const category = String(form.get("category_id") ?? "");
    if (form.get("intent") === "remember")
      return learn({ ...item, allocation, category });
    void run(async () => {
      await decide(data.base, {
        ids: [item.id],
        allocation,
        category_id: category || undefined,
      });
      refresh();
    });
  }
  return (
    <form onSubmit={submit} className="decision">
      <strong className="bigAmount">
        {money(language, item.amount, "EUR")}
      </strong>
      <p>
        {day(language, item.day)} · {t("paidBy")}{" "}
        {report.members.find((m) => m.id === item.payer)?.name}
      </p>
      <strong>{item.counterparty}</strong>
      <p className="bankText">{item.description}</p>
      {item.conflicts.length ? (
        <Conflicts onEdit={edit} data={data} categories={options} item={item} />
      ) : (
        <small>
          {provenance(t, item.category_source)} ·{" "}
          {provenance(t, item.allocation_source)}
        </small>
      )}
      {credit ? (
        <a
          href={
            householdRoute(data.householdId, "review") +
            "?" +
            new URLSearchParams({
              id: item.id,
              start: report.start,
              end: report.end,
              from: "settlement",
            })
          }
        >
          {t("refundReview")}
        </a>
      ) : (
        <>
          <CategorySelect
            categories={options.filter(
              (c) =>
                !["unknown", "income", "transfers"].includes(
                  c.system_key ?? "",
                ),
            )}
            value={item.system === "unknown" ? fallback?.id : item.category}
          />
          <div className="line">
            <label className="check">
              <input type="radio" name="intent" value="once" defaultChecked />
              {t("once")}
            </label>
            <label className="check">
              <input type="radio" name="intent" value="remember" />
              {t("remember")}
            </label>
          </div>
          <div className="choices">
            <button disabled={pending} value={left.id}>
              ← {left.name} 100%
            </button>
            <button disabled={pending} value="shared">
              {t("shared")}
            </button>
            <button disabled={pending} value={right.id}>
              {right.name} 100% →
            </button>
          </div>
        </>
      )}
      <div className="line">
        <button className="quiet" disabled={pending} value="excluded">
          {t("exclude")}
        </button>
        <button
          type="button"
          className="link"
          disabled={pending}
          onClick={skip}
        >
          {t("skip")}
        </button>
      </div>
      {error && <Feedback error={error} />}
    </form>
  );
}
export function SettlementWorkspace(
  props: Props & { all: boolean; setAll: (value: boolean) => void },
) {
  const { data, report, refresh } = props;
  const {
    t,
    i18n: { language },
  } = useTranslation();
  const options = useResource(categories(data.base));
  const { all, setAll } = props;
  const [selected, select] = useState("");
  const [editor, openEditor] = useState<
    { source: Expense } | { rule: EditableRule }
  >();
  const queue = descending(
    report.lines.filter((x) =>
      ["unresolved", "refundReview"].includes(x.status),
    ),
  );
  const item = queue.find((x) => x.id === selected) ?? queue[0];
  const excluded = descending(
    report.lines.filter((x) => ["below", "excluded"].includes(x.status)),
  );
  const eur = (x: string) => money(language, x, "EUR");
  if (editor && options.data)
    return (
      <RuleEditor
        {...editor}
        categories={options.data}
        data={data}
        close={() => openEditor(undefined)}
        onSaved={refresh}
      />
    );
  return (
    <>
      <div className="line">
        <label>
          {t("distribution")}
          <select
            value={all ? "all" : "included"}
            onChange={(e) => setAll(e.target.value === "all")}
          >
            <option value="included">{t("includedPaid")}</option>
            <option value="all">{t("gross")}</option>
          </select>
        </label>
        <span>
          {t("minimum")} {eur(report.minimum)} · {t("below")}{" "}
          {eur(report.below)}
        </span>
      </div>
      <div className="settleGrid">
        <PartnerPanel person={report.members[0]} report={report} all={all} />
        <section className="panel queue">
          <h2>
            {t("queue")} ({queue.length})
          </h2>
          <strong>{eur(volume(queue))}</strong>
          {!item ? (
            <p>{t("cleared")}</p>
          ) : options.data ? (
            <ReviewCard
              {...props}
              key={item.id}
              item={item}
              options={options.data}
              skip={() =>
                select(queue[(queue.indexOf(item) + 1) % queue.length].id)
              }
              edit={(rule) => openEditor({ rule })}
              learn={(x) => {
                openEditor({ source: x });
                window.scrollTo(0, 0);
              }}
            />
          ) : (
            <Feedback error={options.error} />
          )}
          <div className="queueRows">
            {queue.map((x) => (
              <button
                key={x.id}
                className="quiet stat"
                aria-pressed={x === item}
                onClick={() => select(x.id)}
              >
                <span>{x.counterparty || x.description}</span>
                <strong>{eur(x.amount)}</strong>
              </button>
            ))}
          </div>
        </section>
        <PartnerPanel person={report.members[1]} report={report} all={all} />
      </div>
      <ExpenseList title="allExcluded" rows={excluded} report={report} />
    </>
  );
}
