import { useTranslation } from "react-i18next";
import { batchRoute } from "../../api/routes";
import type { ImportResult as Result } from "../../api/imports";
import { day } from "../../i18n/financial";
export function ImportResult({
  householdId,
  result,
}: {
  householdId: string;
  result: Result;
}) {
  const { t, i18n } = useTranslation();
  const counts = [
    "total_count",
    "imported_count",
    "duplicate_count",
    "invalid_count",
    "ambiguous_count",
    "missing_count",
  ] as const;
  return (
    <section className="panel" role="status">
      <h2>
        {t(
          result.outcome === "imported" && !result.imported_count
            ? "overlap"
            : result.outcome,
        )}
      </h2>
      {result.first_booking_date && (
        <p>
          {day(i18n.language, result.first_booking_date)} –{" "}
          {day(i18n.language, result.last_booking_date)}
        </p>
      )}
      <p>{t(result.verification)}</p>
      {[...result.warnings, ...result.errors].map((issue) => (
        <p className="warning" key={issue.code}>
          {t([issue.code, "failure"])}{" "}
          {issue.record && t("record", { number: issue.record })}
        </p>
      ))}
      <dl>
        {counts.map((key) => (
          <div key={key}>
            <dt>{t(key)}</dt>
            <dd>{result[key].toLocaleString(i18n.language)}</dd>
          </div>
        ))}
      </dl>
      {result.batch_id && (
        <a href={batchRoute(householdId, result.batch_id)}>{t("viewBatch")}</a>
      )}
    </section>
  );
}
