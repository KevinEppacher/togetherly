import { categoryColor } from "../../domain/workspace";
import { useTranslation } from "react-i18next";
import { lazy, Suspense } from "react";
import type { Workspace } from "../../workspace";
import {
  getRanking,
  type Ranking,
  type Report,
  type Period,
} from "../../api/expenses";
import { categoryName } from "../../domain/expenses";
import { useResource } from "../../hooks/useResource";
import { money } from "../../i18n/financial";
import { householdRoute } from "../../api/routes";
import { Feedback } from "../Feedback";
import { ScopeFilters } from "./Controls";

const Charts = lazy(() => import("./Charts"));

const colors = [
  "#176553",
  "#bf5220",
  "#345795",
  "#a87812",
  "#644ca0",
  "#3e8585",
  "#9f4166",
  "#537425",
];
type Members = Report["members"];

export function RankingTable({
  rows,
  members,
  link,
}: {
  rows: Ranking[];
  members: Members;
  link?: (id: string) => string;
}) {
  const { t, i18n } = useTranslation();
  const percent = new Intl.NumberFormat(i18n.language, {
    style: "percent",
    maximumFractionDigits: 2,
  });
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>{t("category")}</th>
            {members.map((m) => (
              <th key={m.id}>{m.name}</th>
            ))}
            <th>{t("total")}</th>
            <th>{t("percentage")}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const name = categoryName(t, r.name, r.system);
            return (
              <tr key={r.category}>
                <td>
                  <span
                    className="swatch"
                    style={{ background: categoryColor(r.category) }}
                  />
                  {link ? <a href={link(r.category)}>{name}</a> : name}
                </td>
                {members.map((m) => (
                  <td key={m.id}>
                    {money(i18n.language, r.paid[m.id] ?? "0", "EUR")}
                  </td>
                ))}
                <td>
                  <strong>{money(i18n.language, r.total, "EUR")}</strong>
                </td>
                <td>{percent.format(r.basis_points / 10000)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function CategoryRanking({
  data,
  period,
  members,
}: {
  data: Workspace;
  period: Period;
  members: Members;
}) {
  const { t } = useTranslation();
  const query = new URLSearchParams(location.search);
  const owner = query.get("payer") || "",
    account = query.get("account") || "",
    group = query.get("group") || "all";
  const rows = useResource(
    getRanking(data.base, { ...period, owner, account, group }),
  );
  function link(category: string) {
    return (
      householdRoute(data.householdId, "review") +
      "?" +
      new URLSearchParams({
        ...period,
        payer: owner,
        account,
        status: group,
        category,
        gross: "1",
      })
    );
  }
  return (
    <>
      <h2>{t("ranking")}</h2>
      <p>{t("grossHint")}</p>
      <form className="fields filters">
        <input type="hidden" name="start" value={period.start} />
        <input type="hidden" name="end" value={period.end} />
        <ScopeFilters data={data} query={query} />
        <label>
          {t("group")}
          <select name="group" defaultValue={group}>
            {[
              "all",
              "shared",
              "personal",
              "unresolved",
              "excluded",
              "below",
            ].map((key) => (
              <option key={key} value={key}>
                {t(key === "excluded" ? "allExcluded" : key)}
              </option>
            ))}
          </select>
        </label>
        <button>{t("apply")}</button>
      </form>
      {!rows.data ? (
        <Feedback error={rows.error} />
      ) : rows.data.length ? (
        <>
          <Suspense fallback={<Feedback />}>
            <Charts rows={rows.data} members={members} colors={colors} />
          </Suspense>
          <RankingTable rows={rows.data} members={members} link={link} />
        </>
      ) : (
        <p>{t("empty")}</p>
      )}
    </>
  );
}
