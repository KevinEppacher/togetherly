import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { Workspace } from "../workspace";
import { getReport, getHistory, type Period } from "../api/expenses";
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
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    function refresh() {
      if (document.visibilityState === "visible")
        setRevision((value) => value + 1);
    }
    function restored(event: PageTransitionEvent) {
      if (event.persisted) refresh();
    }
    document.addEventListener("visibilitychange", refresh);
    window.addEventListener("pageshow", restored);
    return () => {
      document.removeEventListener("visibilitychange", refresh);
      window.removeEventListener("pageshow", restored);
    };
  }, []);
  if (data.members.length !== 2)
    return <p className="warning">{t("twoOnly")}</p>;
  return <Live key={revision} data={data} dashboard={dashboard} />;
}
function Live({ data, dashboard }: Props) {
  const { t } = useTranslation();
  const period = periodFromUrl();
  const history = useResource(getHistory(data.base));
  const result = useResource(getReport(data.base, period));
  const report = result.data;
  const params = new URLSearchParams(period);
  const latest = history.data?.[0];
  return (
    <>
      <h1>{t(dashboard ? "overview" : "settlement")}</h1>
      <PeriodSelector period={period} />
      {!report || !history.data ? (
        <Feedback error={result.error || history.error} />
      ) : (
        <>
          <section className="panel settlement-card">
            <strong>{t(report.provisional ? "provisional" : "live")}</strong>
            <Reimbursement report={report} />
            {report.provisional && <p>{t("provisionalHint")}</p>}
            <div className="line">
              <a
                href={householdRoute(data.householdId, "review") + "?" + params}
              >
                {t("pendingCount", { count: report.pending })}
              </a>
              {dashboard && (
                <a
                  href={
                    householdRoute(data.householdId, "settlement") +
                    "?" +
                    params
                  }
                >
                  {t("settlement")}
                </a>
              )}
            </div>
          </section>
          {!dashboard && (
            <SaveForm data={data} report={report} history={history.data} />
          )}
          <Breakdown report={report} detail={!dashboard} />
          {dashboard && (
            <>
              <div className="line">
                <h2>{t("latest")}</h2>
                <a href={householdRoute(data.householdId, "settlements")}>
                  {t("settlements")}
                </a>
              </div>
              {latest ? (
                <SavedCard
                  data={data}
                  snapshot={latest}
                  history={history.data}
                />
              ) : (
                <p>{t("noSettlements")}</p>
              )}
              <CategoryRanking
                data={data}
                period={period}
                members={report.members}
              />
            </>
          )}
        </>
      )}
    </>
  );
}
