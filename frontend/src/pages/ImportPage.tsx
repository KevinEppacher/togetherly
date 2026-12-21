import { useTranslation } from "react-i18next";
import { householdRoute } from "../api/routes";
import type { Workspace } from "../workspace";
import { ImportForm } from "../components/imports/ImportForm";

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
