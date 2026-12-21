import { batchRoute } from "../api/routes";
import { useTranslation } from "react-i18next";
import { batches } from "../api/imports";
import type { Workspace } from "../workspace";
import { useResource } from "../hooks/useResource";
import { Feedback } from "../components/Feedback";
import { day } from "../i18n/financial";
import { formats } from "../i18n";

export function HistoryPage({ householdId, base, accounts }: Workspace) {
  const { t, i18n } = useTranslation();
  const { data, error } = useResource(batches(base));
  const date = (value: string | null) => day(i18n.language, value);
  return (
    <>
      <h1>{t("history")}</h1>
      <p>{t("historyHint")}</p>
      {!data ? (
        <Feedback error={error} />
      ) : !data.length ? (
        <p>{t("noHistory")}</p>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "importedAt",
                  "account",
                  "provider",
                  "complete",
                  "observed",
                  "inserted",
                  "transactions",
                ].map((key) => (
                  <th key={key}>{t(key)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.map((batch) => (
                <tr key={batch.id}>
                  <td>
                    {formats(i18n.language).date.format(
                      new Date(batch.imported_at),
                    )}
                  </td>
                  <td>
                    {
                      accounts.find((item) => item.id === batch.account_id)
                        ?.display_name
                    }
                  </td>
                  <td>{t(batch.bank_provider)}</td>
                  <td>
                    {batch.coverage_start
                      ? date(batch.coverage_start) +
                        " – " +
                        date(batch.coverage_end)
                      : t("unknown")}
                  </td>
                  <td>
                    {batch.first
                      ? date(batch.first) + " – " + date(batch.last)
                      : "—"}
                  </td>
                  <td>{batch.count.toLocaleString(i18n.language)}</td>
                  <td>
                    <a href={batchRoute(householdId, batch.id)}>
                      {t("viewBatch")}
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
