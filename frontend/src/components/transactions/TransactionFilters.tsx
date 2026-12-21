import { label } from "../../domain/expenses";
import { useTranslation } from "react-i18next";
import type { Workspace } from "../../workspace";
import { Feedback } from "../Feedback";
import { useState, type FormEvent } from "react";
import { providers } from "../../api/accounts";
import type { Category } from "../../api/transactions";
import { serializeFilters } from "../../domain/transactionFilters";
export function TransactionFilters({
  data,
  apply,
  batch,
  options,
}: {
  options: Category[] | undefined;
  data: Workspace;
  apply: (params: string) => void;
  batch: string | null;
}) {
  const { t } = useTranslation();
  const [invalid, setInvalid] = useState(false);

  function reset() {
    setInvalid(false);
    apply("");
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const filters = serializeFilters(new FormData(event.currentTarget), batch);
    setInvalid(filters === null);
    if (filters !== null) apply(filters);
  }
  return (
    <form className="panel" onReset={reset} onSubmit={submit}>
      {batch && <p>{t("batchFilter")}</p>}
      <div className="fields filters">
        <label>
          {t("search")}
          <input type="search" name="q" maxLength={256} />
        </label>
        <label>
          {t("account")}
          <select name="account_id">
            <option value="">{t("all")}</option>
            {data.accounts.map((item) => (
              <option key={item.id} value={item.id}>
                {item.display_name}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("owner")}
          <select name="owner_id">
            <option value="">{t("all")}</option>
            {data.members.map((item) => (
              <option key={item.id} value={item.id}>
                {item.display_name}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("provider")}
          <select name="provider">
            <option value="">{t("all")}</option>
            {providers.map((item) => (
              <option key={item} value={item}>
                {t(item)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("direction")}
          <select name="direction">
            <option value="">{t("all")}</option>
            {["incoming", "outgoing"].map((item) => (
              <option key={item} value={item}>
                {t(item)}
              </option>
            ))}
          </select>
        </label>
        {["start", "end"].map((key) => (
          <label key={key}>
            {t(key)}
            <input name={key} type="date" />
          </label>
        ))}
        {["min_minor", "max_minor"].map((key) => (
          <label key={key}>
            {t(key)}
            <input name={key} inputMode="decimal" maxLength={20} />
          </label>
        ))}
        {!!options?.length && (
          <label>
            {t("category")}
            <select name="category_id">
              <option value="">{t("all")}</option>
              {options.map((item) => (
                <option key={item.id} value={item.id}>
                  {label(t, item)}
                </option>
              ))}
            </select>
          </label>
        )}
        <div>
          <button>{t("apply")}</button>
          <button type="reset" className="quiet">
            {t("reset")}
          </button>
        </div>
      </div>
      {invalid && <Feedback error="invalid_input" />}
    </form>
  );
}
