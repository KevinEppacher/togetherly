import { Conflicts } from "./RuleSummary";
import type { Category } from "../../api/transactions";
import { total as expenseTotal } from "../../domain/workspace";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { preview, type Match, type RuleInput } from "../../api/expenses";
import type { Workspace } from "../../workspace";
import {
  allocationName,
  categoryName,
  provenance,
} from "../../domain/expenses";
import { impact, range } from "../../domain/rules";
import { money, day } from "../../i18n/financial";

export function Highlight({ text, hit }: { text: string; hit: string }) {
  const at = text.indexOf(hit);
  return !hit || at < 0 ? (
    text
  ) : (
    <>
      {text.slice(0, at)}
      <mark>{hit}</mark>
      {text.slice(at + hit.length)}
    </>
  );
}
const pageSize = 50;
export function RulePreview({
  data,
  input,
  categories,
  id,
  onDuplicate,
}: {
  data: Workspace;
  input: RuleInput;
  categories: Category[];
  id?: string;
  onDuplicate?: (key: string) => void;
}) {
  const {
    t,
    i18n: { language },
  } = useTranslation();
  const [limit, setLimit] = useState(pageSize);
  const [result, set] = useState<Match[] | "failure">();
  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      preview(data.base, input, id).then(
        (rows) => {
          if (!current) return;
          set(rows);
          if (rows[0]?.duplicate_of) onDuplicate?.(rows[0].duplicate_of);
        },
        () => {
          if (current) set("failure");
        },
      );
    }, 300);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [data.base, input, id, onDuplicate]);
  if (!result || result === "failure")
    return <p role="status">{t(result ?? "loading")}</p>;
  const names = Object.fromEntries(
    data.members.map((m) => [m.id, m.display_name]),
  );
  const eur = (x: string) => money(language, x, "EUR");
  const total = impact(result);
  return (
    <section className="preview">
      <h3>
        {t("matches", { total: result.length })} ·{" "}
        {eur(
          expenseTotal(
            result.filter(
              (x) => BigInt(x.amount) < 0n && x.status !== "movement",
            ),
          ),
        )}
        <br />
        {range(language, input)}
      </h3>
      <p>
        {t("effective")} {total.count} · {eur(total.paid)} · {t("ignored")}{" "}
        {result.length - total.count}
      </p>
      {data.members.map((m) => {
        const x = impact(result, m.id);
        return (
          <p key={m.id}>
            {m.display_name} · {t("actual")} {eur(x.paid)} · {t("share")}{" "}
            {eur(x.share)}
          </p>
        );
      })}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "booking_date",
                "paidBy",
                "description",
                "amount",
                "category",
                "allocation",
                "status",
              ].map((k) => (
                <th key={k}>{t(k)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.slice(0, limit).map((x) => (
              <tr key={x.id}>
                <td>{day(language, x.day)}</td>
                <td>{names[x.payer]}</td>
                <td>
                  <Highlight text={x.counterparty} hit={x.counterparty_hit} />
                  <details
                    className="bankText"
                    open={x.description.length < 90}
                  >
                    <summary>
                      {x.description.length >= 90 && x.description_hit ? (
                        <mark>{x.description_hit}</mark>
                      ) : (
                        t("description")
                      )}
                    </summary>
                    <Highlight text={x.description} hit={x.description_hit} />
                  </details>
                </td>
                <td>{eur(x.amount)}</td>
                <td>{categoryName(t, x.name, x.system)}</td>
                <td>{allocationName(t, x.allocation, names)}</td>
                <td>
                  {x.evaluation === "conflicting" && x.conflicts.length ? (
                    <Conflicts
                      data={data}
                      categories={categories}
                      item={x}
                      editing={id}
                    />
                  ) : (
                    <>
                      {t(x.evaluation)} · {t(x.status)}
                      <br />
                      {provenance(t, x.category_source)} ·{" "}
                      {provenance(t, x.allocation_source)}
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {limit < result.length && (
        <button
          type="button"
          className="quiet"
          onClick={() => setLimit((n) => n + pageSize)}
        >
          {t("moreMatches")}
        </button>
      )}
    </section>
  );
}
