import { useTranslation } from "react-i18next";
import type { Workspace } from "../workspace";
import { getHistory } from "../api/expenses";
import { householdRoute } from "../api/routes";
import { useResource } from "../hooks/useResource";
import { Feedback } from "../components/Feedback";
import { SavedCard } from "../components/expenses/Snapshots";

export function SettlementHistory({ data }: { data: Workspace }) {
  const { t } = useTranslation();
  const history = useResource(getHistory(data.base));
  const id = new URLSearchParams(location.search).get("id");
  if (!history.data) return <Feedback error={history.error} />;
  const list = history.data;
  const rows = id ? list.filter((x) => x.id === id) : list;
  return (
    <>
      <h1>{t("settlements")}</h1>
      {id && (
        <a href={householdRoute(data.householdId, "settlements")}>
          {t("settlements")}
        </a>
      )}
      {!rows.length && <p>{t(id ? "not_found" : "noSettlements")}</p>}
      {rows.map((snapshot) => (
        <SavedCard
          key={snapshot.id}
          data={data}
          snapshot={snapshot}
          history={list}
          detail={!!id}
        />
      ))}
    </>
  );
}
