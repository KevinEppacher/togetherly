import { batchRoute, householdRoute } from "../api/routes";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { upload, type ImportResult, type Workspace } from "../api/finance";
import { useSubmission } from "../hooks/useResource";
import { Feedback } from "../components/Feedback";
import { day } from "../i18n/financial";

function Result({
  householdId,
  result,
}: {
  householdId: string;
  result: ImportResult;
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

export function ImportPage({
  householdId,
  base,
  accounts,
  members,
}: Workspace) {
  const { t, i18n } = useTranslation();
  const [accountId, setAccountId] = useState("");
  const [file, setFile] = useState<File>();
  const [complete, setComplete] = useState(false);
  const [result, setResult] = useState<ImportResult>();
  const [confirmed, setConfirmed] = useState(false);
  const { pending, error, run } = useSubmission();
  const available = accounts.filter((item) => item.is_active);
  const target = available.find((item) => item.id === accountId);
  function choose(chosen?: File) {
    if (!pending) {
      setFile(chosen);
      setResult(undefined);
      setConfirmed(false);
    }
  }
  const oversized = file && file.size > 8 * 1024 * 1024;
  return (
    <>
      <h1>{t("import")}</h1>
      {!available.length ? (
        <a href={householdRoute(householdId, "accounts")}>{t("needAccount")}</a>
      ) : (
        <div className="columns">
          <form
            className="panel"
            onSubmit={(event) => {
              event.preventDefault();
              if (
                !target ||
                !file ||
                oversized ||
                pending ||
                (target.bank_provider === "raiffeisen" && !confirmed)
              )
                return;
              const form = new FormData(event.currentTarget);
              const start = String(form.get("start")),
                end = String(form.get("end"));
              setResult(undefined);
              void run(
                async () => {
                  if (complete && (!start || !end || start > end))
                    throw new Error();
                  setResult(
                    await upload(
                      base,
                      target,
                      file,
                      complete ? { start, end } : undefined,
                    ),
                  );
                },
                complete && start > end ? "invalid_coverage" : "unknownOutcome",
              );
            }}
          >
            <fieldset disabled={pending}>
              <label>
                {t("account")}
                <select
                  required
                  value={accountId}
                  onChange={(event) => {
                    setAccountId(event.target.value);
                    setConfirmed(false);
                    setResult(undefined);
                  }}
                >
                  <option value="">{t("select")}</option>
                  {available.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.display_name} ·{" "}
                      {
                        members.find((member) => member.id === item.owner_id)
                          ?.display_name
                      }{" "}
                      · {t(item.bank_provider)} {item.iban}
                    </option>
                  ))}
                </select>
              </label>
              <label
                className="drop"
                onDragOver={(event) => event.preventDefault()}
                onDrop={(event) => {
                  event.preventDefault();
                  choose(event.dataTransfer.files[0]);
                }}
              >
                {t("file")}
                <input
                  type="file"
                  accept=".csv,text/csv"
                  onChange={(event) => choose(event.target.files?.[0])}
                />
                {file && (
                  <strong>
                    {file.name} ·{" "}
                    {t("bytes", {
                      size: file.size.toLocaleString(i18n.language),
                    })}
                  </strong>
                )}
              </label>
              {oversized && <Feedback error="file_too_large" />}
              <label className="check">
                <input
                  type="checkbox"
                  checked={complete}
                  onChange={(event) => {
                    setComplete(event.target.checked);
                    setResult(undefined);
                  }}
                />
                {t("complete")}
              </label>
              <p>{t("coverageHint")}</p>
              {complete && (
                <div className="fields">
                  <label>
                    {t("start")}
                    <input name="start" type="date" required />
                  </label>
                  <label>
                    {t("end")}
                    <input name="end" type="date" required />
                  </label>
                </div>
              )}
              {target &&
                (target.bank_provider === "raiffeisen" || !target.iban) && (
                  <p className="warning">{t("ownership_unverified")}</p>
                )}
              {target?.bank_provider === "raiffeisen" && (
                <label className="check">
                  <input
                    type="checkbox"
                    required
                    checked={confirmed}
                    onChange={(event) => setConfirmed(event.target.checked)}
                  />
                  {t("confirmAccount", { name: target.display_name })}
                </label>
              )}
              {error && <Feedback error={error} />}
              <button
                disabled={
                  !target ||
                  !file ||
                  oversized ||
                  pending ||
                  (target.bank_provider === "raiffeisen" && !confirmed)
                }
              >
                {t(pending ? "loading" : "confirm")}
              </button>
            </fieldset>
          </form>
          {result && <Result householdId={householdId} result={result} />}
        </div>
      )}
    </>
  );
}
