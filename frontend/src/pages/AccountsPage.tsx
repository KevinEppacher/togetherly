import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  account,
  saveAccount,
  type Account,
  type Workspace,
} from "../api/finance";
import { useResource, useSubmission } from "../hooks/useResource";
import { Feedback } from "../components/Feedback";

export const providers = ["george", "raiffeisen"] as const;

function AccountForm({
  data,
  original,
  cancel,
}: {
  data: Workspace;
  original?: Account;
  cancel: () => void;
}) {
  const { t } = useTranslation();
  const { pending, error, run } = useSubmission();
  return (
    <form
      className="panel"
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const bank_provider = providers.find(
          (provider) => provider === form.get("provider"),
        );
        if (!bank_provider) return;
        void run(async () => {
          await saveAccount(
            data.base,
            {
              display_name: String(form.get("display")),
              bank_provider,
              owner_id: String(form.get("owner")),
              iban: String(form.get("iban")).trim() || null,
              is_active: form.has("active"),
            },
            original?.id,
          );
          window.location.reload();
        });
      }}
    >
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
function Edit({
  data,
  id,
  cancel,
}: {
  data: Workspace;
  id: string;
  cancel: () => void;
}) {
  const { data: original, error } = useResource(
    data.base + "/accounts/" + id,
    account,
  );
  return original ? (
    <AccountForm data={data} original={original} cancel={cancel} />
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
        <section>
          {!data.accounts.length && <p>{t("noAccounts")}</p>}
          {data.accounts.map((item) => (
            <article key={item.id} className="panel">
              <div className="line">
                <strong>{item.display_name}</strong>
                <span className="status-badge">
                  {t(item.is_active ? "active" : "archived")}
                </span>
              </div>
              <p>
                {
                  data.members.find((person) => person.id === item.owner_id)
                    ?.display_name
                }{" "}
                · {t(item.bank_provider)} {item.iban}
              </p>
              <button className="quiet" onClick={() => setSelected(item.id)}>
                {t("edit")}
              </button>
            </article>
          ))}
        </section>
        {selected ? (
          <Edit key={selected} id={selected} data={data} cancel={cancel} />
        ) : (
          <AccountForm data={data} cancel={cancel} />
        )}
      </div>
    </>
  );
}
