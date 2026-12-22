import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import {
  resetDecisions,
  getRefundCandidates,
  getReview,
  getMinimum,
  decide,
  type Expense,
} from "../api/expenses";
import { categories, type Category } from "../api/transactions";
import { householdRoute } from "../api/routes";
import { useResource } from "../hooks/useResource";
import { useExpenseAction } from "../hooks/useExpenseAction";
import { Feedback } from "../components/Feedback";
import {
  AutomaticRules,
  ScopeFilters,
  AllocationSelect,
  CategorySelect,
} from "../components/expenses/Controls";
import { RuleEditor } from "../components/expenses/RuleEditor";
import { ExpenseTable } from "../components/expenses/ExpenseTable";
import { filterReview, reviewStatus, label } from "../domain/expenses";
import { day, money } from "../i18n/financial";
import type { Workspace } from "../workspace";

function Filters({
  data,
  options,
  query,
}: {
  data: Workspace;
  options: Category[];
  query: URLSearchParams;
}) {
  const { t } = useTranslation();
  return (
    <form className="panel">
      <div className="fields filters">
        <label>
          {t("status")}
          <select name="status" defaultValue={reviewStatus(query)}>
            {[
              "pending",
              "all",
              "unresolved",
              "shared",
              "personal",
              "below",
              "excluded",
              "incoming",
              "dismissed",
              "movement",
              "refund",
              "refundReview",
            ].map((k) => (
              <option key={k} value={k}>
                {t(k)}
              </option>
            ))}
          </select>
        </label>
        <ScopeFilters data={data} query={query} />
        <label>
          {t("category")}
          <select name="category" defaultValue={query.get("category") || ""}>
            <option value="">{t("all")}</option>
            {options.map((x) => (
              <option key={x.id} value={x.id}>
                {label(t, x)}
              </option>
            ))}
          </select>
        </label>
        {["start", "end", "min_minor", "max_minor"].map((k) => (
          <label key={k}>
            {t(k)}
            <input
              name={k}
              type={k.endsWith("minor") ? "text" : "date"}
              defaultValue={query.get(k) || ""}
            />
          </label>
        ))}
        <div className="line">
          <button>{t("apply")}</button>
          <a href={householdRoute(data.householdId, "review")}>{t("reset")}</a>
        </div>
      </div>
    </form>
  );
}

function RefundOptions({ base, credit }: { base: string; credit: Expense }) {
  const { t, i18n } = useTranslation();
  const candidates = useResource(
    getRefundCandidates(base, credit.day, credit.id),
  );
  if (!candidates.data)
    return <option disabled>{t(candidates.error ?? "loading")}</option>;
  return (
    <>
      {!candidates.data.length && (
        <option disabled>{t("noRefundCandidates")}</option>
      )}
      {candidates.data.map((x) => (
        <option key={x.id} value={x.id}>
          {day(i18n.language, x.day)} · {x.bank} · {x.counterparty}{" "}
          {x.description} · {money(i18n.language, x.amount, "EUR")}{" "}
          {x.refundable_before && (
            <>
              · {t("availableRefund")}{" "}
              {money(i18n.language, x.refundable_before, "EUR")}
            </>
          )}
        </option>
      ))}
    </>
  );
}
export function ReviewPage({ data }: { data: Workspace }) {
  const { t, i18n } = useTranslation();
  const list = useResource(getReview(data.base));
  const options = useResource(categories(data.base));
  const minimum = useResource(getMinimum(data.base));
  const [ids, setIds] = useState<string[]>([]);
  const [source, setSource] = useState<Expense>();
  const { pending, error, save } = useExpenseAction();
  const query = new URLSearchParams(location.search);
  const destination =
    query.get("from") === "settlement"
      ? () =>
          householdRoute(data.householdId, "settlement") +
          "?" +
          new URLSearchParams({
            start: query.get("start") || "",
            end: query.get("end") || "",
          })
      : undefined;
  const names = Object.fromEntries(
    data.members.map((m) => [m.id, m.display_name]),
  );
  function toggle(id: string) {
    setIds((current) =>
      current.includes(id) ? current.filter((x) => x !== id) : [...current, id],
    );
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const value = (key: string) => String(form.get(key) || "") || undefined;
    const refund_of = value("refund");
    save(
      () =>
        decide(
          data.base,
          refund_of
            ? { ids, refund_of }
            : {
                ids,
                allocation: value("allocation"),
                category_id: value("category_id"),
              },
        ),
      refund_of && correction
        ? () =>
            householdRoute(data.householdId, "settlement") +
            "?" +
            new URLSearchParams(correction)
        : destination,
    );
  }
  function learn(item: Expense) {
    setSource(item);
    window.scrollTo(0, 0);
  }
  if (!list.data || !options.data || minimum.data === undefined)
    return <Feedback error={list.error || options.error || minimum.error} />;
  const rows = filterReview(list.data, query);
  const selected = rows?.filter((x) => ids.includes(x.id)) ?? [];
  const correction = selected.length === 1 ? selected[0].correction : null;
  const credit =
    selected.length === 1 &&
    selected[0].status !== "movement" &&
    BigInt(selected[0].amount) > 0n;
  return (
    <>
      <h1>{t("review")}</h1>
      {query.has("id") && (
        <div className="line">
          <a href={householdRoute(data.householdId, "review")}>
            {t("reviewQueue")}
          </a>
          {destination && <a href={destination()}>{t("settlement")}</a>}
        </div>
      )}
      {data.members.length !== 2 && <p className="warning">{t("twoOnly")}</p>}
      {source && (
        <RuleEditor
          key={source.id}
          data={data}
          categories={options.data}
          source={source}
          close={() => setSource(undefined)}
        />
      )}
      <Filters data={data} options={options.data} query={query} />
      {!rows ? (
        <Feedback error="invalid_input" />
      ) : (
        <>
          {rows.length > 0 && (
            <form className="panel decisions" onSubmit={submit}>
              <div className="fields filters">
                <label className="check">
                  <input
                    type="checkbox"
                    checked={ids.length === rows.length}
                    onChange={(e) =>
                      setIds(e.target.checked ? rows.map((x) => x.id) : [])
                    }
                  />
                  {t("selectAll", { count: rows.length })}
                </label>
                <CategorySelect categories={options.data} optional />
                <AllocationSelect data={data} optional />
                <button disabled={!ids.length || pending}>
                  {t("oneTime", { count: ids.length })}
                </button>
              </div>
              {selected.some(
                (x) =>
                  x.category_source === "manual" ||
                  (x.allocation_source === "manual" && !x.refund_of),
              ) && (
                <AutomaticRules
                  disabled={pending}
                  apply={(field) =>
                    save(
                      () => resetDecisions(data.base, ids, field),
                      destination,
                    )
                  }
                />
              )}
              {selected.some((x) => x.refund_of) && <p>{t("refundLinked")}</p>}
              {credit && correction && (
                <p className="warning">
                  {t("refundCorrection", {
                    start: day(i18n.language, correction.start),
                    end: day(i18n.language, correction.end),
                  })}
                </p>
              )}
              {credit && (
                <label>
                  {t("refundHint")}
                  <select name="refund" key={selected[0].id}>
                    <option value="">{t("none")}</option>
                    <RefundOptions base={data.base} credit={selected[0]} />
                  </select>
                </label>
              )}
              {error && <Feedback error={error} />}
            </form>
          )}
          <ExpenseTable
            rows={rows}
            minimum={minimum.data}
            names={names}
            selection={{ ids, toggle, learn }}
          />
        </>
      )}
    </>
  );
}
