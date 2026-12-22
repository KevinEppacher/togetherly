import { lazy, Suspense } from "react";
import { useTranslation } from "react-i18next";
import type { Expense, Report } from "../../api/expenses";
import {
  categoryName,
  allocationName,
  provenance,
} from "../../domain/expenses";
import { memberExpenses, volume } from "../../domain/workspace";
import { money, day } from "../../i18n/financial";

type Props = {
  report: Report;
  person: Report["members"][number];
  all: boolean;
};
const SpendingChart = lazy(() => import("./SpendingChart"));
export function ExpenseList({
  rows,
  title,
  report,
  id,
}: {
  rows: Expense[];
  title: string;
  report: Report;
  id?: string;
}) {
  const {
    t,
    i18n: { language },
  } = useTranslation();
  const names = Object.fromEntries(report.members.map((m) => [m.id, m.name]));
  const eur = (x: string) => money(language, x, "EUR");
  return (
    <details className="bookings">
      <summary>
        {t(title)} ({rows.length}) {!id && eur(volume(rows))}
      </summary>
      {!rows.length && <p>{t("empty")}</p>}
      {rows.map((x) => (
        <article key={x.id}>
          <strong>
            {x.counterparty || x.description} · {eur(x.amount)}
          </strong>
          <p>
            {day(language, x.day)} · {categoryName(t, x.name, x.system)} ·{" "}
            {t("paidBy")} {names[x.payer]}
          </p>
          <p>
            {id ? allocationName(t, x.allocation, names) : t(x.status)} ·{" "}
            {provenance(t, x.allocation_source)}
          </p>
          {id && (
            <strong>
              {t("share")} {eur(x.shares[id])}
            </strong>
          )}
        </article>
      ))}
    </details>
  );
}
export function PartnerPanel(props: Props) {
  const { report, person } = props;
  const {
    t,
    i18n: { language },
  } = useTranslation();
  const rows = memberExpenses(report, person.id);
  const metrics = {
    paid: person.paid,
    sharedPaid: rows.sharedPaid,
    personal: rows.own,
    share: person.share,
    balance: person.balance,
  };
  return (
    <section className="panel partner">
      <h2>{person.name}</h2>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <SpendingChart {...props} />
      </Suspense>
      <div>
        {Object.entries(metrics).map(([k, v]) => (
          <div key={k} className="stat">
            <span>{t(k)}</span>
            <strong>{money(language, v, "EUR")}</strong>
          </div>
        ))}
      </div>
      {(["joint", "personal", "otherPaid"] as const).map((k) => (
        <ExpenseList
          key={k}
          title={k}
          rows={rows[k]}
          report={report}
          id={person.id}
        />
      ))}
    </section>
  );
}
