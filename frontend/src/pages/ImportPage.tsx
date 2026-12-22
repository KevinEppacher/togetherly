import { useTranslation } from "react-i18next";
import { householdRoute } from "../api/routes";
import type { Workspace } from "../workspace";
import { ImportForm } from "../components/imports/ImportForm";

import { useResource } from "../hooks/useResource";
import { getRecommendation } from "../api/expenses";
import { day } from "../i18n/financial";
function Guidance({ base }: { base: string }) {
  const {
    t,
    i18n: { language },
  } = useTranslation();
  const { data } = useResource(getRecommendation(base));
  if (!data) return null;
  return (
    <p>
      {data.start > data.end
        ? t("caughtUp")
        : t("exportPeriod", {
            start: day(language, data.start),
            end: day(language, data.end),
          })}
    </p>
  );
}
export function ImportPage({
  householdId,
  base,
  accounts,
  members,
}: Workspace) {
  const { t } = useTranslation();
  const available = accounts.filter((item) => item.is_active);
  return (
    <>
      <h1>{t("import")}</h1>
      {members.length === 2 && <Guidance base={base} />}
      {available.length ? (
        <ImportForm
          householdId={householdId}
          base={base}
          available={available}
          members={members}
        />
      ) : (
        <a href={householdRoute(householdId, "accounts")}>{t("needAccount")}</a>
      )}
    </>
  );
}
