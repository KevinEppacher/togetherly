import { useTranslation } from "react-i18next";
import type { Workspace } from "../../workspace";
import { Feedback } from "../Feedback";
import type { FormEvent } from "react";
import {
  providers,
  saveAccount,
  type Account,
  type AccountInput,
} from "../../api/accounts";
import { useSubmission } from "../../hooks/useResource";

function accountInput(form: FormData): AccountInput | undefined {
  const bank_provider = providers.find(
    (provider) => provider === form.get("provider"),
  );
  if (!bank_provider) return;
  return {
    display_name: String(form.get("display")),
    bank_provider,
    owner_id: String(form.get("owner")),
    iban: String(form.get("iban")).trim() || null,
    is_active: form.has("active"),
  };
}

export function AccountForm({
  data,
  original,
  cancel,
  onSaved,
}: {
  data: Workspace;
  original?: Account;
  onSaved: () => void;
  cancel: () => void;
}) {
  const { t } = useTranslation();
  const { pending, error, run } = useSubmission();

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = accountInput(new FormData(event.currentTarget));
    if (!input) return;
    void run(async () => {
      await saveAccount(data.base, input, original?.id);
      onSaved();
    });
  }
  return (
    <form className="panel" onSubmit={submit}>
      <h2>{t(original ? "edit" : "newAccount")}</h2>
      <div className="fields">
        <label>
          {t("display")}
          <input
            name="display"
            defaultValue={original?.display_name}
            required
            maxLength={150}
          />
        </label>
        <label>
          {t("owner")}
          <select name="owner" defaultValue={original?.owner_id}>
            {data.members.map((person) => (
              <option key={person.id} value={person.id}>
                {person.display_name}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("provider")}
          <select name="provider" defaultValue={original?.bank_provider}>
            {providers.map((provider) => (
              <option key={provider} value={provider}>
                {t(provider)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("iban")}
          <input
            name="iban"
            maxLength={150}
            autoComplete="off"
            defaultValue={original?.iban ?? ""}
          />
        </label>
      </div>
      <label className="check">
        <input
          name="active"
          type="checkbox"
          defaultChecked={original?.is_active ?? true}
        />
        {t("active")}
      </label>
      {original && <p>{t("identityHint")}</p>}
      {error && <Feedback error={error} />}
      <button disabled={pending}>{t("save")}</button>
      {original && (
        <button type="button" className="quiet" onClick={cancel}>
          {t("cancel")}
        </button>
      )}
    </form>
  );
}
