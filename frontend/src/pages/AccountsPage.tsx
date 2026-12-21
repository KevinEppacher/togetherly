import { useTranslation } from "react-i18next";
import { useState } from "react";
import type { Workspace } from "../workspace";
import { accountDetails } from "../api/accounts";
import { useResource } from "../hooks/useResource";
import { Feedback } from "../components/Feedback";
import { AccountForm } from "../components/accounts/AccountForm";
import { AccountList } from "../components/accounts/AccountList";

function refresh() {
  window.location.reload();
}
function Edit({
  data,
  id,
  cancel,
}: {
  data: Workspace;
  id: string;
  cancel: () => void;
}) {
  const { data: original, error } = useResource(accountDetails(data.base, id));
  return original ? (
    <AccountForm
      onSaved={refresh}
      data={data}
      original={original}
      cancel={cancel}
    />
  ) : (
    <Feedback error={error} />
  );
}
export function AccountsPage(data: Workspace) {
  const { t } = useTranslation();
  const [selected, setSelected] = useState("");
  const cancel = () => setSelected("");
  return (
    <>
      <h1>{t("accounts")}</h1>
      <div className="columns">
        <AccountList data={data} onEdit={setSelected} />
        {selected ? (
          <Edit key={selected} id={selected} data={data} cancel={cancel} />
        ) : (
          <AccountForm onSaved={refresh} data={data} cancel={cancel} />
        )}
      </div>
    </>
  );
}
