import { useTranslation } from "react-i18next";
import type { Report } from "../../api/expenses";
import { money, day } from "../../i18n/financial";
import { ExpenseTable } from "./ExpenseTable";
import { RankingTable } from "./Ranking";

export function Reimbursement({ report }: { report: Report }) {
  const { t, i18n } = useTranslation();
  const name = (id: string | null) =>
    report.members.find((m) => m.id === id)?.name;
  return (
    <strong className="reimbursement">
      {report.debtor
        ? t("owes", {
            debtor: name(report.debtor),
            creditor: name(report.creditor),
            amount: money(i18n.language, report.reimbursement, "EUR"),
          })
        : t("balanced")}
    </strong>
  );
}
export function Breakdown({
  report,
  detail = false,
  saved = false,
}: {
  report: Report;
  detail?: boolean;
  saved?: boolean;
}) {
  const { t, i18n } = useTranslation();
  const eur = (value: string) => money(i18n.language, value, "EUR");
  const names = Object.fromEntries(report.members.map((m) => [m.id, m.name]));
  return (
    <>
      <section className="panel">
        <h2>{t("netSummary")}</h2>
        <div className="metrics">
          {(
            [
              "included",
              "joint",
              "personal",
              "below",
              "excluded",
              "unresolved",
            ] as const
          ).map((k) => (
            <div key={k}>
              {t(k)}
              <strong>{eur(report[k])}</strong>
            </div>
          ))}
        </div>
        <p>
          {t("pendingCount", { count: report.pending })} · {t("minimum")}{" "}
          {eur(report.minimum)}
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {["members", "paid", "share", "balance"].map((k) => (
                  <th key={k}>{t(k)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {report.members.map((m) => (
                <tr key={m.id}>
                  <td>{m.name}</td>
                  <td>{eur(m.paid)}</td>
                  <td>{eur(m.share)}</td>
                  <td>{eur(m.balance)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          {t("gross")} <strong>{eur(report.gross)}</strong>
        </p>
        <p>{t("grossHint")}</p>
      </section>
      {detail && (
        <>
          <section className="panel">
            <h2>{t("coverage")}</h2>
            {report.coverage.map((c) => (
              <p key={c.account || c.name}>
                {c.name} · {t(c.complete ? "complete" : "incomplete")} ·{" "}
                {c.ranges
                  .map((range) =>
                    range
                      .split(" – ")
                      .map((value) => day(i18n.language, value))
                      .join(" – "),
                  )
                  .join(", ") || t("unknown")}
              </p>
            ))}
            <p>{t("rounding")}</p>
          </section>
          {saved && (
            <>
              <h2>{t("ranking")}</h2>
              <RankingTable rows={report.ranking} members={report.members} />
            </>
          )}
          <h2>{t("breakdown")}</h2>
          <ExpenseTable
            rows={report.lines}
            names={names}
            minimum={report.minimum}
            breakdown
          />
        </>
      )}
    </>
  );
}
