import type { FormEvent } from "react";
import { useTranslation } from "react-i18next";
import type { Workspace } from "../../workspace";
import {
  completeReport,
  saveReport,
  type Report,
  type Period,
  type Snapshot,
} from "../../api/expenses";
import { householdRoute } from "../../api/routes";
import { formats } from "../../i18n";
import { day, money } from "../../i18n/financial";
import { useExpenseAction } from "../../hooks/useExpenseAction";
import { Feedback } from "../Feedback";
import { Reimbursement, Breakdown } from "./Breakdown";

function overlaps(snapshot: Snapshot, period: Period) {
  return (
    snapshot.status !== "superseded" &&
    snapshot.report.start <= period.end &&
    snapshot.report.end >= period.start
  );
}
export function SaveForm({
  data,
  report,
  history,
}: {
  data: Workspace;
  report: Report;
  history: Snapshot[];
}) {
  const { t } = useTranslation();
  const { save, pending, error } = useExpenseAction();
  const period = { start: report.start, end: report.end };
  const same = history.filter(
    (x) =>
      x.status !== "superseded" &&
      x.report.start === period.start &&
      x.report.end === period.end,
  );
  const previous = same[0];
  const blocked =
    report.provisional &&
    history.some(
      (s) =>
        !s.report.provisional &&
        s.report.start === period.start &&
        s.report.end === period.end,
    );
  const overlap = history.some(
    (s) => s.id !== previous?.id && overlaps(s, period),
  );
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    save(
      () =>
        saveReport(
          data.base,
          period,
          previous?.id,
          form.has("overlap"),
          form.has("provisional"),
          report.version,
        ),
      (id) => householdRoute(data.householdId, "settlements") + "?id=" + id,
    );
  }
  return (
    <form className="panel" onSubmit={submit}>
      {previous && <p className="warning">{t("revisionWarning")}</p>}
      {overlap && (
        <label className="check">
          <input type="checkbox" required name="overlap" />
          {t("overlapWarning")}
        </label>
      )}
      {blocked && <p className="warning">{t("provisionalRevision")}</p>}
      {report.provisional && !blocked && (
        <label className="check">
          <input type="checkbox" required name="provisional" />
          {t("acceptProvisional")}
        </label>
      )}
      {error && <Feedback error={error} />}
      {error === "staleReport" && (
        <button type="button" onClick={() => location.reload()}>
          {t("refresh")}
        </button>
      )}
      <button disabled={pending || blocked}>
        {t(previous ? "saveRevision" : "saveSettlement")}
      </button>
    </form>
  );
}

export function SavedCard({
  data,
  snapshot,
  history,
  detail = false,
}: {
  data: Workspace;
  snapshot: Snapshot;
  history: Snapshot[];
  detail?: boolean;
}) {
  const { t, i18n } = useTranslation();
  const { save, pending, error } = useExpenseAction();
  const { report, id, status, settled_at, created, previous } = snapshot;
  const url = householdRoute(data.householdId, "settlements") + "?id=";
  const period = new URLSearchParams({ start: report.start, end: report.end });
  const date = (value: string) =>
    formats(i18n.language).date.format(new Date(value));
  const next = history.find((s) => s.previous === id);
  return (
    <>
      <section className="panel">
        <div className="line">
          <a href={url + id}>
            {day(i18n.language, report.start)} –{" "}
            {day(i18n.language, report.end)}
          </a>
          <strong>{t(status)}</strong>
        </div>
        {previous && <p className="warning">{t("revisionPayment")}</p>}
        <Reimbursement report={report} />
        <p>
          {t("joint")} · {money(i18n.language, report.joint, "EUR")}
        </p>
        <p>
          {t("created")} {date(created)}{" "}
          {settled_at && " · " + t("settledAt") + " " + date(settled_at)}
        </p>
        {previous && <a href={url + previous}>{t("previousRevision")}</a>}
        {next ? (
          <a href={url + next.id}>{t("replacement")}</a>
        ) : (
          <strong>{t("latestRevision")}</strong>
        )}
        {report.provisional && (
          <p className="warning">{t("provisionalHint")}</p>
        )}
        {!next && history.some((s) => s.id !== id && overlaps(s, report)) && (
          <p className="warning">{t("overlapWarning")}</p>
        )}
        {detail && !next && (
          <>
            <a
              href={
                householdRoute(data.householdId, "settlement") + "?" + period
              }
            >
              {t("correct")}
            </a>
            {status === "open" && (
              <>
                <p>{t("completionHint")}</p>
                <button
                  disabled={pending}
                  onClick={() => {
                    if (window.confirm(t("completionHint")))
                      save(() => completeReport(data.base, id));
                  }}
                >
                  {t("markSettled")}
                </button>
              </>
            )}
            {error && <Feedback error={error} />}
          </>
        )}
      </section>
      {detail && <Breakdown report={report} detail saved />}
    </>
  );
}
