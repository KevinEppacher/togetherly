import { useTranslation } from "react-i18next";
import {
  categoryName,
  allocationName,
  provenance,
} from "../../domain/expenses";
import type { Expense } from "../../api/expenses";
import { day, money } from "../../i18n/financial";

export type Selection = {
  ids: string[];
  toggle: (id: string) => void;
  learn: (item: Expense) => void;
};
export function ExpenseTable({
  rows,
  names,
  minimum,
  selection,
  breakdown = false,
}: {
  rows: Expense[];
  names: Record<string, string>;
  minimum: string;
  selection?: Selection;
  breakdown?: boolean;
}) {
  const { t, i18n } = useTranslation();
  const eur = (value: string) => money(i18n.language, value, "EUR");
  if (!rows.length) return <p>{t("empty")}</p>;
  return (
    <div className="scroll">
      <table className="expenses">
        <thead>
          <tr>
            {selection && <th>{t("choose")}</th>}
            <th>{t("booking_date")}</th>
            <th>{t("owner")}</th>
            <th>{t("category")}</th>
            <th>{t("amount")}</th>
            <th>{t("allocation")}</th>
            {breakdown && <th>{t("share")}</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((x) => (
            <tr key={x.id}>
              {selection && (
                <td>
                  <input
                    aria-label={
                      t("choose") + " " + (x.counterparty || x.description)
                    }
                    type="checkbox"
                    checked={selection.ids.includes(x.id)}
                    onChange={() => selection.toggle(x.id)}
                  />
                </td>
              )}
              <td>
                {day(i18n.language, x.day)}
                <br />
                <strong>{x.counterparty}</strong>
                <div className="source-text">{x.description}</div>
                {selection && (
                  <button className="link" onClick={() => selection.learn(x)}>
                    {t("learn")}
                  </button>
                )}
              </td>
              <td>
                {names[x.payer]}
                <br />
                {x.bank}
              </td>
              <td>
                {categoryName(t, x.name, x.system)}
                <small>{provenance(t, x.category_source)}</small>
              </td>
              <td>{eur(x.amount)}</td>
              <td>
                <strong>
                  {x.status === "below"
                    ? t("belowReason", { amount: eur(minimum) })
                    : t(x.status)}
                </strong>
                {x.status === "personal" && (
                  <small>
                    {t(
                      x.allocation === "payer" || x.payer === x.allocation
                        ? "selfPaid"
                        : "otherPaid",
                    )}
                  </small>
                )}
                {x.status === "unresolved" && (
                  <small>
                    {t(
                      x.system === "unknown"
                        ? "needsCategory"
                        : x.allocation !== "unresolved"
                          ? "checkTransfer"
                          : "needsAllocation",
                    )}
                  </small>
                )}
                <small>
                  {allocationName(t, x.allocation, names)} ·{" "}
                  {provenance(t, x.allocation_source)}
                </small>
                {x.refund_of && x.status === "refundReview" && (
                  <p className="warning">{t("refundHistory")}</p>
                )}
                {x.refund_of && (
                  <small>
                    {t("refundOf")} {x.refund_of}
                    {x.original_day &&
                      x.original_amount &&
                      x.original_payer &&
                      x.original_source &&
                      x.refundable_before && (
                        <>
                          <br />
                          {day(i18n.language, x.original_day)} ·{" "}
                          {names[x.original_payer]} · {eur(x.original_amount)} ·{" "}
                          {provenance(t, x.original_source)} · {t("refundable")}{" "}
                          {eur(x.refundable_before)}
                        </>
                      )}
                  </small>
                )}
                {breakdown && (
                  <details>
                    <summary>{t("reference")}</summary>
                    {x.id}
                  </details>
                )}
              </td>
              {breakdown && (
                <td>
                  {Object.entries(x.shares).map(([id, value]) => (
                    <div key={id}>
                      {names[id]} {eur(value)}
                    </div>
                  ))}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
