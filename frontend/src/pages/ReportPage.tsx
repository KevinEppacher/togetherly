import { SettlementWorkspace } from "../components/expenses/SettlementWorkspace";

import { day, money } from "../i18n/financial";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { Workspace } from "../workspace";
import {
  getReport,
  getRecommendation,
  getHistory,
  type Snapshot,
  type Period,
} from "../api/expenses";
import { householdRoute } from "../api/routes";
import { periodFromUrl } from "../domain/expenses";
import { SaveForm, SavedCard } from "../components/expenses/Snapshots";
import { useResource } from "../hooks/useResource";
import { Feedback } from "../components/Feedback";
import { Breakdown, Reimbursement } from "../components/expenses/Breakdown";
import { CategoryRanking } from "../components/expenses/Ranking";

function PeriodSelector({ period }: { period: Period }) {
  const { t } = useTranslation();
  return (
    <div className="periods">
      <form className="line">
        <label>
          {t("month")}
          <input
            type="month"
            name="month"
            required
            defaultValue={period.start.slice(0, 7)}
          />
        </label>
        <button>{t("apply")}</button>
      </form>
      <form className="line">
        {(["start", "end"] as const).map((k) => (
          <label key={k}>
            {t(k)}
            <input name={k} type="date" required defaultValue={period[k]} />
          </label>
        ))}
        <button>{t("apply")}</button>
      </form>
    </div>
  );
}

type Props = { data: Workspace; dashboard: boolean };
export function ReportPage({ data, dashboard }: Props) {
  const { t } = useTranslation();
  if (data.members.length !== 2)
    return <p className="warning">{t("twoOnly")}</p>;
  return <Live data={data} dashboard={dashboard} />;
}
function Live({ data, dashboard }: Props) {
  const {
    t,
    i18n: { language },
  } = useTranslation();
  const next = useResource(getRecommendation(data.base));
  const history = useResource(getHistory(data.base));
  const saved = history.data ?? [];
  const latest = saved.find((s) => s.id === next.data?.last);
  const query = new URLSearchParams(location.search);
  const custom = ["start", "end", "month"].some((k) => query.has(k));
  const format = (period: Period) =>
    [period.start, period.end].every((value) =>
      Number.isFinite(Date.parse(value)),
    )
      ? day(language, period.start) + " – " + day(language, period.end)
      : t("invalid_coverage");
  const period = custom
    ? periodFromUrl()
    : next.data && { start: next.data.start, end: next.data.end };
  return (
    <>
      <h1>{t(dashboard ? "overview" : "settlement")}</h1>
      {latest && (
        <div className="line">
          <a
            href={
              householdRoute(data.householdId, "settlements") +
              "?id=" +
              latest.id
            }
          >
            {t("lastFinal")} · {format(latest.report)} · {t(latest.status)}
          </a>
          {latest.status === "superseded" && (
            <p className="warning">{t("provisionalRevision")}</p>
          )}
          {dashboard && latest.previous && (
            <p className="warning">{t("revisionPayment")}</p>
          )}
          {dashboard && <Reimbursement report={latest.report} />}
        </div>
      )}
      {next.data && (
        <p>
          {t("recommended")} ·{" "}
          {next.data.start > next.data.end ? t("caughtUp") : format(next.data)}
        </p>
      )}
      {period && (
        <>
          {period.start <= period.end && (
            <strong>
              {t("periodLabel")} · {format(period)}
            </strong>
          )}
          <PeriodSelector period={period} />
        </>
      )}
      {next.data?.last && period && period.start > next.data.start && (
        <p className="warning">{t("gap")}</p>
      )}
      {!period || !history.data ? (
        <Feedback error={history.error || next.error} />
      ) : period.start > period.end ? (
        <p>{t(custom ? "invalid_coverage" : "caughtUp")}</p>
      ) : (
        <LiveReport
          data={data}
          dashboard={dashboard}
          period={period}
          saved={history.data}
        />
      )}
      {dashboard && history.data && (
        <>
          <h2>
            <a href={householdRoute(data.householdId, "settlements")}>
              {t("settlements")}
            </a>
          </h2>
          {!history.data.length && <p>{t("noSettlements")}</p>}
          {history.data.map((snapshot) => (
            <SavedCard
              key={snapshot.id}
              data={data}
              snapshot={snapshot}
              history={saved}
            />
          ))}
        </>
      )}
    </>
  );
}
function LiveReport({
  data,
  dashboard,
  period,
  saved,
}: Props & { period: Period; saved: Snapshot[] }) {
  const {
    t,
    i18n: { language },
  } = useTranslation();
  const [revision, setRevision] = useState(0);
  const [all, setAll] = useState(false);
  const result = useResource(getReport(data.base, period), revision);
  const report = result.data;
  const params = new URLSearchParams(period);
  if (!report) return <Feedback error={result.error} />;
  const missing = report.coverage.filter((c) => !c.complete);
  return (
    <>
      {missing.length > 0 && (
        <p className="warning">
          {t("incomplete")} · {missing.map((c) => c.name).join(", ")}
        </p>
      )}
      {!dashboard && (
        <SettlementWorkspace
          all={all}
          setAll={setAll}
          data={data}
          report={report}
          refresh={() => setRevision((n) => n + 1)}
        />
      )}
      <section className="panel settlement-card">
        <strong>{t(report.provisional ? "provisional" : "live")}</strong>
        <Reimbursement report={report} />
        {report.provisional && <p>{t("provisionalHint")}</p>}
        <div className="line">
          <a href={householdRoute(data.householdId, "review") + "?" + params}>
            {t("pendingCount", { count: report.pending })} ·{" "}
            {money(language, report.unresolved, "EUR")}
          </a>
          {dashboard && (
            <a
              href={
                householdRoute(data.householdId, "settlement") + "?" + params
              }
            >
              {t("settlement")}
            </a>
          )}
        </div>
      </section>
      {!dashboard && <SaveForm data={data} report={report} history={saved} />}
      <details>
        <summary>{t("calculation")}</summary>
        <p>{t("formula")}</p>
        <Breakdown report={report} detail={!dashboard} />
      </details>
      {dashboard && (
        <CategoryRanking data={data} period={period} members={report.members} />
      )}
    </>
  );
}
